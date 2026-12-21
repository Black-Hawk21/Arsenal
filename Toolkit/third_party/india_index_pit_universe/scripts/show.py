import json, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r = json.load(open(f'{ROOT}/build_report.json'))
for k in sys.argv[1:]:
    print('==', k, r[k]['start_count'])
    for i in r[k]['issues']:
        print('  ', i)
    for v in r[k]['validation_rows']:
        if v['result'] not in ('MATCH',):
            print('  ', v['result'], v['date'], v['snapshot_count'], v['reconstructed_count'], v['date_shift_days'],
                  '+snap:', v['in_snapshot_not_reconstructed'][:300], '| +rec:', v['in_reconstructed_not_snapshot'][:300],
                  v.get('stale_matches_state_from', ''))
