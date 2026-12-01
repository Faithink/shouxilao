"""Add future projections and compact-risk cases ONLY to marked synthetic fixtures."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def extend():
    for base in [ROOT / '.review/home/data', ROOT / 'data']:
        if base.is_symlink() or not (base / '.synthetic-review.json').is_file():
            raise RuntimeError('Refusing unmarked synthetic data: ' + str(base))
        pool = json.loads((base / 'pool.json').read_text())
        for summary in pool['stocks']:
            path = base / 'stocks' / (summary['code'] + '.json')
            detail = json.loads(path.read_text())
            if detail['ttm_dps'] > 0:
                detail['forward'] = [
                    {'date': '2026-12-18', 'cash': round(detail['ttm_dps'] * .4, 4), 'declared': True},
                    {'date': '2027-07-12', 'cash': round(detail['ttm_dps'] * .6, 4), 'declared': False},
                ]
                detail['pending'] = [{'period': '2026年中报', 'plan': '合成待实施分红方案',
                                      'reg': '2026-12-17', 'ex': '2026-12-18', 'progress': '已公告'}]
            if detail['code'] == '000333':
                detail['price'] = summary['price'] = 25
            if detail['code'] == '601088':
                detail['date'] = summary['date'] = '2026-11-10'
            path.write_text(json.dumps(detail, ensure_ascii=False, indent=2) + '\n')
        (base / 'pool.json').write_text(json.dumps(pool, ensure_ascii=False, indent=2) + '\n')
    print('Added synthetic forecast, pending dividend, stale quote and multiple-risk cases. No transaction dates changed.')


if __name__ == '__main__':
    extend()
