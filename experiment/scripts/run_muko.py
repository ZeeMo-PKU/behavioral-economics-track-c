"""Check, replay, or run the MUKO DeepSeek experiment."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'experiment/configs/MUKO_执行配置_v0.3.json'
CONDITIONS = {'N', 'PL', 'PH', 'ML', 'MH'}
ENDPOINT = 'https://api.deepseek.com/chat/completions'
ACTIONS = ('立即购买', '继续比较', '放弃该款')
PLACEHOLDER = re.compile(r'\{\{[^}]*\}\}')
LIKE_LINE = re.compile(r'^点赞：(\d+)$', re.MULTILINE)


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def write_json(path, item):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(item, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def parse_reply(content, reason_limit):
    try:
        data = json.loads(content)
    except (ValueError, TypeError):
        return None, 'invalid_json'
    if not isinstance(data, dict) or set(data) != {'意愿', '行动', '理由'}:
        return None, 'invalid_fields'
    if type(data['意愿']) is not int or not 1 <= data['意愿'] <= 7:
        return None, 'invalid_score'
    if data['行动'] not in ACTIONS:
        return None, 'invalid_action'
    reason = data['理由']
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= reason_limit or '\n' in reason.strip():
        return None, 'invalid_reason'
    return data, None


def check_schedule(config, schedule):
    rows = csv_rows(schedule)
    materials = csv_rows(ROOT / config['review_packs'])
    packs = defaultdict(dict)
    for comment in materials:
        packs[comment['pack_id']][int(comment['position'])] = comment
    if len(materials) != 100 or len(packs) != 20 or any(set(pack) != set(range(1, 6)) for pack in packs.values()):
        raise ValueError('Expected 20 review packs with five uniquely positioned reviews each.')
    if len(rows) != 750 or len({row['运行编号'] for row in rows}) != 750:
        raise ValueError('Expected 750 unique trial IDs.')
    if [int(row['运行顺序']) for row in rows] != list(range(1, 751)):
        raise ValueError('Unexpected run order.')
    counts = Counter((row['角色'], row['条件']) for row in rows)
    if {condition for _, condition in counts} != CONDITIONS or len(counts) != 25 or set(counts.values()) != {30}:
        raise ValueError('Expected five personas, five conditions, and 30 trials per combination.')
    baselines = {row['角色']: row['用户提示词'] for row in rows if row['条件'] == 'N'}
    matched = defaultdict(dict)
    for row in rows:
        trial = row['运行编号']
        if not re.fullmatch(r'MUKO-[A-E]-(N|PL|PH|ML|MH)-\d{2}-[123]', trial):
            raise ValueError(f'Invalid trial identifier: {trial}')
        user = row['用户提示词']
        if PLACEHOLDER.search(user) or user.count(config['reason_clause']) != 1:
            raise ValueError(f'Unresolved or outdated prompt: {trial}')
        if any(row[key] for key in ('实际用户提示词', '原始回复', '重试回复', '意愿', '行动')):
            raise ValueError(f'Unexpected execution result in the schedule: {trial}')
        if row['条件'] == 'N':
            if user != baselines[row['角色']] or any(row[key] for key in ('评论包', '配对编号', '点赞数（按评论顺序）')):
                raise ValueError(f'Malformed baseline metadata: {trial}')
            if '【页面转载的社媒评论】' in user or LIKE_LINE.search(user):
                raise ValueError(f'Malformed baseline stimulus: {trial}')
            continue
        prefix, stimulus = user.split('\n\n【页面转载的社媒评论】\n', 1)
        comments, question = stimulus.split('\n\n【决策】', 1)
        if prefix + '\n\n【决策】' + question != baselines[row['角色']]:
            raise ValueError(f'Product card or decision question varies across conditions: {trial}')
        direction, level = row['条件']
        pack = row['评论包']
        if pack != row['配对编号'] + '-' + direction:
            raise ValueError(f'Pack ID does not match the condition: {trial}')
        likes = row['点赞数（按评论顺序）'].split('|')
        expected = [line for position, n in enumerate(likes, 1)
                    for line in (packs[pack][position]['review_text'], f'点赞：{n}')]
        if len(likes) != 5 or comments.splitlines() != expected:
            raise ValueError(f'Review order, text, or likes differ from the scheduled values: {trial}')
        key = (row['角色'], pack, row['重复序号'])
        if level in matched[key]:
            raise ValueError(f'Duplicate high or low trial: {trial}')
        matched[key][level] = (row['系统提示词'], LIKE_LINE.sub('点赞：#', user), list(map(int, likes)))
    if len(matched) != 300:
        raise ValueError('Expected 300 high/low comparisons.')
    for key, levels in matched.items():
        if set(levels) != {'L', 'H'}:
            raise ValueError(f'Missing high/low counterpart: {key}')
        low, high = levels['L'], levels['H']
        if low[:2] != high[:2] or not all(a < b for a, b in zip(low[2], high[2], strict=True)):
            raise ValueError(f'High/low varies beyond the number of likes: {key}')
    print('CHECK: 750 trials, 600 with reviews, 150 without reviews, 300 exact high/low comparisons.')
    return rows


def replay(path, config):
    records = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not records:
        raise ValueError(f'No pilot records: {path}')
    counts = Counter()
    for record in records:
        final = None
        for item in record['attempts']:
            parsed, error = parse_reply(item.get('content'), config['reason_limit'])
            if 'content' in item and error != item.get('parse_error'):
                raise ValueError(f'Parser result diverges for {record["trial_id"]}: {error}')
            if parsed is not None:
                final = parsed
                break
        if final != record['parsed']:
            raise ValueError(f'Parsed output differs for {record["trial_id"]}')
        counts['有效' if final else '缺失'] += 1
    print(f'REPLAY {path.parent.name}: {len(records)} trials, {counts["有效"]} valid, {counts["缺失"]} missing.')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_reply(key, parameters, messages):
    payload = json.dumps({**parameters, 'messages': messages}, ensure_ascii=False).encode('utf-8')
    request = Request(ENDPOINT, data=payload, headers={
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + key,
    })
    when = datetime.now(timezone.utc).isoformat()
    try:
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            body = json.load(response)
        choice = body['choices'][0]
        return {'at_utc': when, 'content': choice['message'].get('content'), 'finish_reason': choice.get('finish_reason'),
                'model': body.get('model'), 'response_id': body.get('id'), 'usage': body.get('usage')}
    except HTTPError as error:
        if error.code in (400, 401, 402, 403, 404):
            raise ValueError(f'DeepSeek returned HTTP {error.code}.') from None
        return {'at_utc': when, 'http_status': error.code, 'parse_error': 'http_error'}
    except (URLError, TimeoutError):
        return {'at_utc': when, 'parse_error': 'connection_error'}
    except (KeyError, IndexError, TypeError, ValueError):
        return {'at_utc': when, 'parse_error': 'invalid_api_response'}


def export_results(output, records):
    columns = ['试次', '角色', '条件', '配对编号', '评论包', '请求模型', '调用次数', '状态', '意愿', '行动', '理由']
    temporary = output / '结果.csv.tmp'
    with temporary.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for record in records:
            parsed = record['parsed'] or {}
            writer.writerow({'试次': record['trial_id'], '角色': record['role'], '条件': record['condition'],
                             '配对编号': record['pair_id'], '评论包': record['review_pack'],
                             '请求模型': record['parameters']['model'], '调用次数': len(record['attempts']),
                             '状态': '有效' if parsed else '缺失', **{key: parsed.get(key, '') for key in ('意愿', '行动', '理由')}})
    temporary.replace(output / '结果.csv')


def run(config, schedule, rows, output, workers=1):
    key = os.environ.get('DEEPSEEK_API_KEY', '').strip()
    if not key:
        raise ValueError('DEEPSEEK_API_KEY is required for API requests.')
    output.mkdir(parents=True, exist_ok=True)
    lock = output / '.running'
    try:
        with lock.open('x', encoding='utf-8') as file:
            file.write(str(os.getpid()))
    except FileExistsError:
        raise ValueError(f'Output is locked. If the previous process stopped, check its PID before clearing {lock}.') from None
    try:
        manifest = {'config': config, 'schedule_sha256': hashlib.sha256(schedule.read_bytes()).hexdigest(),
                    'pack_sha256': hashlib.sha256((ROOT / config['review_packs']).read_bytes()).hexdigest()}
        manifest_path = output / '运行配置.json'
        records_dir = output / 'raw'
        if manifest_path.exists():
            if json.loads(manifest_path.read_text(encoding='utf-8')) != manifest:
                raise ValueError('This output contains records for a different schedule or configuration.')
        elif any(p != lock for p in output.iterdir()):
            raise ValueError('This output directory must be empty for a new run.')
        else:
            write_json(manifest_path, manifest)
        records_dir.mkdir(exist_ok=True)
        def execute(row):
            trial = row['运行编号']
            messages = [
                {'role': 'system', 'content': row['系统提示词']},
                {'role': 'user', 'content': row['用户提示词']},
            ]
            attempts = []
            parsed = None
            for _ in range(config['attempt_limit']):
                item = request_reply(key, config['parameters'], messages)
                if 'content' in item:
                    parsed, item['parse_error'] = parse_reply(item['content'], config['reason_limit'])
                attempts.append(item)
                if parsed is not None:
                    break
            record = {
                'trial_id': trial, 'role': row['角色'], 'condition': row['条件'],
                'pair_id': row['配对编号'], 'review_pack': row['评论包'],
                'parameters': config['parameters'], 'messages': messages,
                'attempts': attempts, 'parsed': parsed,
            }
            write_json(records_dir / f'{trial}.json', record)
            print(f'{trial}: {"valid" if parsed else "missing"}', flush=True)
            return record

        try:
            remaining = [row for row in rows if not (records_dir / f'{row["运行编号"]}.json').is_file()]
            if remaining:
                first = execute(remaining.pop(0))
                if not any('content' in item for item in first['attempts']):
                    raise ValueError('The first pending trial did not return a model reply; bulk dispatch stopped.')
            with ThreadPoolExecutor(max_workers=workers) as pool:
                queued = iter(remaining)
                pending = {pool.submit(execute, row) for row in (next(queued, None) for _ in range(workers)) if row}
                while pending:
                    completed, pending = wait(pending, return_when=FIRST_COMPLETED)
                    for future in completed:
                        future.result()
                    for _ in completed:
                        row = next(queued, None)
                        if row:
                            pending.add(pool.submit(execute, row))
        finally:
            records = []
            for row in rows:
                trial = row['运行编号']
                path = records_dir / f'{trial}.json'
                if path.is_file():
                    record = json.loads(path.read_text(encoding='utf-8'))
                    if record['trial_id'] != trial:
                        raise ValueError(f'Unexpected trial ID in {path}')
                    records.append(record)
            export_results(output, records)
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('check', 'replay', 'run'))
    parser.add_argument('--pilot', type=Path, nargs='+')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--workers', type=int, choices=range(1, 17), default=1)
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text(encoding='utf-8'))
    schedule = ROOT / config['schedule']
    try:
        if args.mode == 'replay':
            if not args.pilot:
                parser.error('replay requires --pilot PATH [PATH ...]')
            for path in args.pilot:
                replay(path, config)
        else:
            rows = check_schedule(config, schedule)
            if args.mode == 'run':
                if args.output is None:
                    parser.error('run requires --output PATH')
                run(config, schedule, rows, args.output, args.workers)
    except (ValueError, KeyError, OSError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

