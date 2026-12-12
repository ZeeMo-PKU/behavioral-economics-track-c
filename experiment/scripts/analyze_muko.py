"""Validate a completed MUKO run and produce its acceptance tables."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import random
from statistics import fmean

from run_muko import ROOT, csv_rows, parse_reply

CELL_ORDER = ('N', 'PL', 'PH', 'ML', 'MH')
COMMENT_CELLS = CELL_ORDER[1:]
LABELS = {'N': '无评论', 'PL': '正评低赞', 'PH': '正评高赞', 'ML': '负评低赞', 'MH': '负评高赞'}
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261212


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_run(output):
    manifest = json.loads((output / '运行配置.json').read_text(encoding='utf-8'))
    config = manifest['config']
    schedule = ROOT / config['schedule']
    packs = ROOT / config['review_packs']
    if (hashlib.sha256(schedule.read_bytes()).hexdigest() != manifest['schedule_sha256']
            or hashlib.sha256(packs.read_bytes()).hexdigest() != manifest['pack_sha256']):
        raise ValueError('The schedule or comment packs differ from the execution manifest.')
    scheduled = csv_rows(schedule)
    exported = csv_rows(output / '结果.csv')
    ids = [row['运行编号'] for row in scheduled]
    paths = {path.stem: path for path in (output / 'raw').glob('*.json')}
    if len(ids) != 750 or len(set(ids)) != 750 or set(ids) != paths.keys():
        raise ValueError(f'Expected all 750 unique scheduled trials, found {len(paths)} raw records.')
    if ids != [row['试次'] for row in exported]:
        raise ValueError('The runner CSV differs from the schedule order.')
    records = []
    response_ids = set()
    for scheduled_row, exported_row in zip(scheduled, exported, strict=True):
        trial = scheduled_row['运行编号']
        record = json.loads(paths[trial].read_text(encoding='utf-8'))
        expected = {
            'trial_id': trial, 'role': scheduled_row['角色'], 'condition': scheduled_row['条件'],
            'pair_id': scheduled_row['配对编号'], 'review_pack': scheduled_row['评论包'],
            'parameters': config['parameters'],
            'messages': [{'role':'system','content':scheduled_row['系统提示词']},
                         {'role':'user','content':scheduled_row['用户提示词']}],
        }
        if any(record[k] != value for k, value in expected.items()):
            raise ValueError(f'The input for {trial} differs from the run configuration.')
        attempts = record['attempts']
        if not 1 <= len(attempts) <= config['attempt_limit']:
            raise ValueError(f'Invalid number of attempts for {trial}.')
        parsed = None
        for attempt in attempts:
            if parsed is not None:
                raise ValueError(f'An already valid response was retried: {trial}')
            if 'content' in attempt:
                parsed, error = parse_reply(attempt['content'], config['reason_limit'])
                if error != attempt.get('parse_error'):
                    raise ValueError(f'Parse result changed for {trial}.')
            response_id = attempt.get('response_id')
            if response_id:
                if response_id in response_ids:
                    raise ValueError(f'Duplicate API response identifier for {trial}.')
                response_ids.add(response_id)
        if (parsed != record['parsed'] or (exported_row['状态'] == '有效') != bool(parsed)
                or int(exported_row['调用次数']) != len(attempts)):
            raise ValueError(f'CSV, parser, or raw record disagree for {trial}.')
        if parsed and (str(parsed['意愿']) != exported_row['意愿']
                       or parsed['行动'] != exported_row['行动'] or parsed['理由'] != exported_row['理由']):
            raise ValueError(f'CSV values disagree for {trial}.')
        if not parsed and any(exported_row[k] for k in ('意愿','行动','理由')):
            raise ValueError(f'Missing response has exported outcome values for {trial}.')
        record.update(run_order=int(scheduled_row['运行顺序']), repetition=int(scheduled_row['重复序号']),
                      like_counts=scheduled_row['点赞数（按评论顺序）'])
        records.append(record)
    return records


def summarize(records):
    roles = sorted({record['role'] for record in records})
    raw_by_condition = defaultdict(list)
    pack_observations = defaultdict(list)
    baselines = defaultdict(list)
    for record in records:
        condition = record['condition']
        raw_by_condition[condition].append(record)
        if record['parsed']:
            outcome = record['parsed']['意愿']
            if condition == 'N':
                baselines[record['role']].append(outcome)
            else:
                pack_observations[(record['role'], record['pair_id'], condition)].append(outcome)
    if set(baselines) != set(roles):
        raise ValueError('At least one persona has no valid baseline observation.')
    baseline_by_role = {role: fmean(baselines[role]) for role in roles}
    matched = []
    for role, pair in sorted({(role, pair) for role, pair, _ in pack_observations}):
        if all(pack_observations[(role, pair, c)] for c in COMMENT_CELLS):
            scores = {c: fmean(pack_observations[(role, pair, c)]) for c in COMMENT_CELLS}
            contrast = scores['PH'] - scores['MH'] - scores['PL'] + scores['ML']
            matched.append((role, pair, scores, contrast))
    if not matched:
        raise ValueError('There are no complete role-by-pair contrasts.')
    by_pack = defaultdict(list)
    for _, pack, _, contrast in matched:
        by_pack[pack].append(contrast)
    rng = random.Random(BOOTSTRAP_SEED)
    pack_values = list(by_pack.values())
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        groups = rng.choices(pack_values, k=len(pack_values))
        draws.append(fmean(value for group in groups for value in group))
    draws.sort()
    intervals = (draws[int(0.025 * (len(draws) - 1))], draws[int(0.975 * (len(draws) - 1))])
    leave_one = [fmean(contrast for _, pair, _, contrast in matched if pair != pack) for pack in by_pack] if len(by_pack) > 1 else []
    means = {'N': fmean(baseline_by_role.values()), **{c:fmean(scores[c] for _,_,scores,_ in matched) for c in COMMENT_CELLS}}
    return raw_by_condition, baseline_by_role, matched, by_pack, means, intervals, leave_one


def write_review(output, records):
    by_condition, baselines, matched, by_pack, means, interval, leave_one = summarize(records)
    usable = sum(record['parsed'] is not None for record in records)
    attempts = [item for record in records for item in record['attempts']]
    first = sum(record['attempts'][0].get('parse_error') is None for record in records)
    errors = Counter(item['parse_error'] for item in attempts if item.get('parse_error'))
    missing = [r['trial_id'] for r in records if not r['parsed']]
    api_models = Counter(item['model'] for item in attempts if item.get('model'))
    with (output/'原始回复.jsonl').open('w', encoding='utf-8', newline='\n') as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + '\n')
    rows = []
    for r in records:
        parsed = r['parsed'] or {}
        rows.append({
            '运行顺序':r['run_order'], '试次':r['trial_id'], '角色':r['role'], '条件':r['condition'],
            '配对编号':r['pair_id'], '评论包':r['review_pack'], '重复序号':r['repetition'],
            '点赞数':r['like_counts'], '请求模型':r['parameters']['model'],
            '返回模型':next((item['model'] for item in reversed(r['attempts']) if item.get('model')), ''),
            '调用次数':len(r['attempts']), '首次有效':'是' if r['attempts'][0].get('parse_error') is None else '否',
            '状态':'有效' if parsed else '缺失', '意愿':parsed.get('意愿',''), '行动':parsed.get('行动',''),
            '理由':parsed.get('理由',''), '理由字数':len(parsed['理由'].strip()) if parsed else '',
            '最后错误':r['attempts'][-1].get('parse_error') or '',
            '输入Token':sum((item.get('usage') or {}).get('prompt_tokens',0) for item in r['attempts']),
            '输出Token':sum((item.get('usage') or {}).get('completion_tokens',0) for item in r['attempts']),
        })
    write_csv(output/'验收数据.csv',rows)
    write_csv(output/'点赞交互_角色与评论包.csv', [
        {'角色':role,'配对编号':pair,'无评论均分':baselines[role],
         **{f'{c}均分':scores[c] for c in COMMENT_CELLS},'点赞交互':contrast}
        for role,pair,scores,contrast in matched
    ])
    count_lines = []
    for condition in CELL_ORDER:
        group = by_condition[condition]
        valid = [r['parsed'] for r in group if r['parsed']]
        immediate = sum(r['行动']=='立即购买' for r in valid)
        rate = f'{immediate/len(valid):.1%}' if valid else '—'
        group_first = sum(r['attempts'][0].get('parse_error') is None for r in group)
        count_lines.append(f'| {LABELS[condition]} | {group_first}/{len(group)} | {len(valid)}/{len(group)} | {means[condition]:.3f} | {immediate}/{len(valid)}（{rate}） |')
    interaction = fmean(contrast for *_,contrast in matched)
    positive_gap = means['PH']-means['PL']
    negative_gap = means['MH']-means['ML']
    assert abs(positive_gap-negative_gap-interaction)<1e-10
    number_twenty = sum(bool(r['parsed']) and len(r['parsed']['理由'].strip())<=20 for r in records)
    instant_tokens = sum((a.get('usage') or {}).get('total_tokens',0) for a in attempts)
    utc8 = timezone(timedelta(hours=8))
    dates = [datetime.fromisoformat(item['at_utc']).astimezone(utc8) for item in attempts]
    models_text = '、'.join(f'{name}（{count} 份）' for name,count in sorted(api_models.items()))
    failure_names = {'invalid_reason':'理由不合要求','invalid_json':'JSON 无法解析','invalid_fields':'字段不合要求',
                    'invalid_score':'意愿值不合要求','invalid_action':'行动不合要求','invalid_api_response':'API 回复格式异常',
                    'http_error':'HTTP 错误','connection_error':'连接错误'}
    failure_text = '、'.join(f'{failure_names.get(old_error, old_error)} {count} 次' for old_error,count in errors.items())
    quality_note = f'请求异常包括 {failure_text}。' if errors else '所有请求均返回有效回复。'
    interval_note = '区间覆盖 0，本次数据未显示明确的点赞放大效应。' if interval[0] <= 0 <= interval[1] else ''
    loo_display = [0.0 if abs(value) < 0.0005 else value for value in leave_one]
    lines = [
        '# MUKO 保温杯 DeepSeek 正式实验验收','',
        f'按 v0.3 完成 750 个计划试次。北京时间 {min(dates).strftime("%Y-%m-%d %H:%M")} 至 {max(dates).strftime("%H:%M")} 发起请求。'
        f'模型返回标识为 {models_text}。复用第二轮预实验的采样参数，按排程顺序提交，最多 12 个请求同时在途。导出按原排程顺序整理。','',
        '## 执行和数据质量','',
        f'- 首次有效 **{first}/750（{first/750:.1%}）**。重试后有效 **{usable}/750（{usable/750:.1%}）**，共 {len(missing)} 条缺失。'
        f'发起 {len(attempts):,} 次请求尝试，API 返回总用量 {instant_tokens:,} token。',
        f'- {quality_note}有效理由中 {number_twenty}/{usable} 条在 20 字以内，'
        '有效判定沿用 40 字上限。',
        f'- 缺失试次：{"、".join(missing) if missing else "无"}。已归档实际输入、原始回复和请求记录。','',
        '| 条件 | 首次有效 | 最终有效 | 购买意愿均分（1–7） | 立即购买 |','| --- | ---: | ---: | ---: | ---: |',
        *count_lines,'',
        '评论条件均分使用完整配对上的等权均值。无评论组先按角色求均值，再对五个角色等权汇总。立即购买列按该条件的全部有效试次计算。','',
        '## 点赞交互','',
        f'低赞组的正负意愿差为 **{means["PL"]-means["ML"]:.3f} 分**，高赞组为 **{means["PH"]-means["MH"]:.3f} 分**。'
        f'按预先约定的差中差，点赞交互点估计为 **{interaction:+.3f} 分**。'
        f'正评从低赞到高赞变动 {positive_gap:+.3f} 分，负评变动 {negative_gap:+.3f} 分。','',
        f'先在同一角色、评论包和条件内对有效重复求均值，再对 {len(matched)}/50 个四条件完整的角色 × 配对比较等权汇总。'
        f'按 {len(by_pack)} 对评论包整组重抽样 {BOOTSTRAP_DRAWS:,} 次，95% 百分位区间为 [{interval[0]:.3f}, {interval[1]:.3f}] 分。{interval_note}'
        + (f'逐一剔除一对评论包时，估计范围为 [{min(loo_display):.3f}, {max(loo_display):.3f}] 分。' if leave_one else ''),'',
        '| Persona | 完整配对数 | 交互估计（分） |','| --- | ---: | ---: |'
    ]
    for role in sorted(baselines):
        values = [contrast for current,_,_,contrast in matched if role==current]
        score = (f'{fmean(values):+.3f}' if abs(fmean(values)) >= 0.0005 else '0.000') if values else '—'
        lines.append(f'| {role} | {len(values)} | {score} |')
    lines += ['','重抽样区间描述对现有评论包的敏感度。五种 Persona 是固定场景，重复调用共享模型和提示词。这些结果只适用于本次模型、商品和评论设置。','',
              '[750 行验收数据](验收数据.csv) · [完整输入与原始回复 JSONL](原始回复.jsonl) · [点赞交互明细](点赞交互_角色与评论包.csv) · [执行配置与排程哈希](运行配置.json)','']
    (output/'正式实验验收.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'{usable}/750 valid, {first}/750 first-pass, contrast {interaction:+.3f}, interval {interval}, {len(matched)} matched cells.')
    print(f'Attempts {len(attempts)}, tokens {instant_tokens}, errors {dict(errors)}, condition means {means}.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    records = load_run(args.output)
    write_review(args.output, records)


if __name__ == '__main__':
    main()

