"""Measure a small concurrent public-question smoke test over trusted HTTPS."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
import statistics
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


QUESTIONS = (
    'What types of savings accounts does AU Bank offer?',
    'How can I apply for a new car loan?',
    'What documents are needed to open an AU Savings Account?',
    'Tell me about AU fixed deposits.',
    'How do I use video banking?',
    'What loan options are available at AU Bank?',
)


def request_one(base, number):
    start = time.perf_counter()
    first_answer = None
    path = ''
    event = ''
    done = False
    status = 0
    try:
        request = Request(base + '/v1/chat',
                          data=json.dumps({'message': QUESTIONS[number % len(QUESTIONS)]}).encode(),
                          headers={'Content-Type': 'application/json', 'Accept': 'text/event-stream'})
        with urlopen(request, timeout=300) as response:
            status = response.status
            for line in response:
                text = line.decode('utf-8').strip()
                if text.startswith('event: '):
                    event = text[7:]
                elif text.startswith('data: '):
                    data = json.loads(text[6:])
                    if event == 'answer' and data.get('verified') is True:
                        first_answer = time.perf_counter() - start
                        path = data.get('path', '')
                    elif event == 'done':
                        done = data.get('outcome') == 'ok'
    except HTTPError as error:
        status = error.code
    except Exception:
        pass
    return {'request': number + 1, 'http': status, 'path': path,
            'complete': done, 'first_answer_s': first_answer,
            'total_s': round(time.perf_counter() - start, 3)}


def percentile(values, fraction):
    return sorted(values)[max(0, ceil(len(values) * fraction) - 1)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True, help='HTTPS URL of your AWS demo')
    parser.add_argument('--users', type=int, choices=range(1, 7), default=3)
    args = parser.parse_args()
    base = args.url.rstrip('/')
    if urlsplit(base).scheme != 'https' or not urlsplit(base).hostname:
        parser.error('Supply the deployed HTTPS URL.')
    with ThreadPoolExecutor(max_workers=args.users) as executor:
        results = list(executor.map(lambda n: request_one(base, n), range(args.users)))
    for result in results:
        print(json.dumps(result))
    successes = [item for item in results if item['complete'] and item['first_answer_s'] is not None]
    if successes:
        for field in ('first_answer_s', 'total_s'):
            values = [item[field] for item in successes]
            print(f'{field}: p50={statistics.median(values):.3f}, p95={percentile(values, .95):.3f}')
    print(f'Completed: {len(successes)}/{len(results)}. Includes verified refusals; inspect path separately.')


if __name__ == '__main__':
    main()
