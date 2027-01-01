"""Build per-asset comparisons; never pool dollar MAE across assets."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(name):
    return json.loads((HERE / name).read_text())


def main():
    phase1 = []
    phase4 = []
    phase2 = []
    for model in ('naive', 'arima', 'lightgbm'):
        for scope in ('original', 'expanded'):
            result = read(f'phase1_{scope}_{model}.json')['models'][model]
            if result['status'] != 'measured':
                raise ValueError((model, scope, result))
            frame = pd.DataFrame(result['runs'])
            for symbol, group in frame.groupby('series'):
                phase1.append({'scope': scope, 'symbol': symbol, 'model': model, 'origins': len(group),
                               'mae': group.mae.mean(), 'rmse': group.rmse.mean()})
    for model in ('naive', 'arima', 'lightgbm', 'dlinear', 'chronos_bolt', 'simons_25m'):
        for scope in ('original', 'expanded'):
            result = read(f'phase4_{scope}_{model}.json')
            frame = pd.DataFrame(result['runs'])
            for symbol, group in frame.groupby('symbol'):
                phase4.append({'scope': scope, 'symbol': symbol, 'model': model, 'origins': len(group),
                               'mae': group.mae.mean(), 'rmse': group.rmse.mean(),
                               'mean_wall_s': group.wall_s.mean(), 'peak_rss_mib': group.peak_rss_bytes.max()/2**20})
    for model in ('naive', 'drift', 'arima_css', 'lgb_lags', 'lgb_technical'):
        result = read(f'phase2_{model}.json')
        for symbol, horizons in result['results'].items():
            for horizon, models in horizons.items():
                agg = models[model]['aggregate']
                phase2.append({'symbol': symbol, 'horizon': int(horizon), 'model': model, **agg})
    p1, p2, p4 = map(pd.DataFrame, (phase1, phase2, phase4))
    for frame in (p1, p4):
        baseline = frame[frame.model == 'naive'].set_index(['scope', 'symbol']).mae
        frame['improvement_vs_naive_pct'] = [100*(1-row.mae/baseline.loc[(row.scope,row.symbol)]) for row in frame.itertuples()]
    p1.to_csv(HERE / 'phase1_summary.csv', index=False)
    p2.to_csv(HERE / 'phase2_summary.csv', index=False)
    p4.to_csv(HERE / 'phase4_summary.csv', index=False)
    risk = pd.read_csv(HERE / 'phase3/summary.csv')
    vol = risk[(risk.split == 'holdout') & (risk.regime == 'all') & (risk.model == 'lightgbm')]
    lines = ['# QS 1~4차 및 일별 파일럿 재실험 — 2026-12-18', '',
        '## 범위와 해석', '',
        '- 확장 패널: SPY·QQQ·IWM·AAPL·MSFT·NVDA·KO. COST는 추가하지 않았다. KO는 NYSE 소비재 외부 비교 대상이다.',
        '- 1차: Naive·ARIMA CSS·LightGBM, 7거래일 가격 경로, 20 origin. 과거 AAPL 2015~2017 원본 재현과 2018~2025 7종목 확장을 분리했다.',
        '- 2차: Naive·Drift·ARIMA CSS·LightGBM lags/technical, 1·5·7·20일 후 종가, 종목·기간별 44 origin.',
        '- 3차: 과거 변동성·EWMA·과거 최대낙폭·LightGBM, 5·20일 위험 예측. 기존 2019~2023/2024~2025 구분을 유지했다.',
        '- 4차: Naive·ARIMA CSS·LightGBM·DLinear 방식 구현·Chronos-Bolt Tiny·Simons-25M, 1차와 같은 20 origin/7일 경로. 원본과 확장 실행을 분리했다.',
        '- 일별 파일럿: 7종목 Naive·Drift·Ridge, 1·5·7·20일, operational/controlled_history 각각 1,699 평가일. 종목 수를 독립 표본 수로 세지 않는다.',
        '- 모든 확장 실험은 개발용 탐색 재실험이다. 기존에 열람한 2024~2025 구간을 다시 사용했으므로 새 독립 최종 holdout으로 부르지 않는다. 거래비용 포함 전략 백테스트는 수행하지 않았다.', '',
        '## 데이터와 재현 한계', '',
        '- 7종목 모두 2018-01-02~2025-12-31, 2,011거래일. 누락·중복·비정상 OHLCV·40% 초과 종가 점프·5% 초과 조정계수 점프 검사를 통과했다. 보간이나 임의 거래일 제거는 하지 않았다.',
        '- 공개 parquet 원천과 추출 CSV의 SHA는 과거 manifest와 다르다. 과거 snapshot 전체를 확보하지 못했으므로 2·3차의 바이트 단위 재현을 주장하지 않는다. legacy_target_audit.json에서 기존 4종목 × 4기간 × 44개 정답 종가가 모두 일치함을 확인했다. 전체 학습 OHLCV 동일성을 증명한 것은 아니다.',
        '- close는 공개 아카이브의 분할 보정·배당 미재투자 가격이며 과거 당시 데이터 vintage가 아니다. 새 공급원 독립 검증과 운영 데이터 사용권 검증은 이번 실행 범위 밖이다.',
        '- 두 사전학습 모델의 가중치 SHA는 기존 기록과 일치한다. Simons config와 일부 README는 다르며 environment.json에 기록했다. 패키지/호스트도 달라 리소스 수치를 과거 호스트와 직접 비교하지 않는다. 사전학습 기간 중복은 해결되지 않았다.',
        '- 종목별 달러 MAE는 서로 가격 수준이 달라 합산 성능으로 판단하지 않는다. 아래는 각 종목의 동일 origin Naive 대비 개선율이며, 양수일수록 오차가 작다.', '',
        '## 1차 원본 AAPL 재현', '', '| 모델 | MAE (USD) | Naive 대비 개선 |', '|---|---:|---:|']
    for row in p1[p1.scope == 'original'].itertuples():
        lines.append(f'| {row.model} | {row.mae:.6f} | {row.improvement_vs_naive_pct:+.2f}% |')
    lines += ['', '## 2차 Technical LightGBM — Naive 대비 MAE 개선', '', '| 종목 | 1일 | 5일 | 7일 | 20일 |', '|---|---:|---:|---:|---:|']
    for symbol, group in p2[p2.model == 'lgb_technical'].groupby('symbol'):
        values = group.set_index('horizon').mae_improvement_pct
        lines.append('| '+symbol+' | '+' | '.join(f'{values[h]:+.2f}%' for h in (1,5,7,20))+' |')
    lines += ['', '전체 모델별 MAE·RMSE·개선율·paired bootstrap 구간은 phase2_summary.csv에 있다. 점추정치만으로 우월성을 판단하지 않는다.', '',
        '## 3차 LightGBM — 과거 위험 기준선 대비 MAE 개선', '', '| 종목 | 변동성 5일 | 변동성 20일 | 최대낙폭 5일 | 최대낙폭 20일 |', '|---|---:|---:|---:|---:|']
    for symbol, group in vol.groupby('ticker'):
        values = group.set_index(['target','horizon']).mae_improvement_pct
        lines.append('| '+symbol+' | '+' | '.join(f'{values.loc[(t,h)]:+.2f}%' for t,h in [('volatility',5),('volatility',20),('drawdown',5),('drawdown',20)])+' |')
    lines += ['', '이는 이미 열람한 과거 holdout 구간의 재실행이다. EWMA와의 비교, 구간별 신뢰구간과 고위험 국면 결과는 phase3/summary.csv 및 results.json을 함께 확인한다.', '',
        '## 4차 확장 7종목 — Naive 대비 MAE 개선', '', '| 종목 | DLinear 방식 | Chronos-Bolt Tiny | Simons-25M |', '|---|---:|---:|---:|']
    for symbol, group in p4[p4.scope == 'expanded'].groupby('symbol'):
        values = group.set_index('model').improvement_vs_naive_pct
        lines.append('| '+symbol+' | '+' | '.join(f'{values[m]:+.2f}%' for m in ('dlinear','chronos_bolt','simons_25m'))+' |')
    lines += ['', '원본 AAPL 재현과 전 모델의 종목별 MAE·RMSE·시간·메모리는 phase4_summary.csv에 있다. 기존 2.98% Simons 개선은 원본 AAPL 구간에 한정된 결과다. 가격 경로 오차와 2차 종가 오차는 합치지 않는다.', '',
        '## 검증과 재실행', '',
        '- 기존 30개 및 확장 패널/거래일/KO 포함 위험 집계/DLinear 미래 데이터 불변성 4개, 총 34개 테스트 통과. Python compile 및 git diff 검사 통과.',
        '- 실행 명령·종료 코드는 execution.json, phase4_execution.json과 execution_corrections.json에 있다. 3차 첫 시도에서 종목 확장 집계의 변수 참조 오류가 발생해 수정하고 전체 3차를 재실행했다. 최종 완료 여부는 corrections 기록과 results.json을 확인한다.',
        '- 원본 파일과 기존 결과는 덮어쓰지 않았다. 원시 시세와 파일럿 전체 ledger는 gitignore 대상이며 manifest/집계/모델 평가 결과를 보관한다. 운영 DB·배포·자동 수집 설정은 변경하지 않았다.',
        '- 재현: environment.json의 버전을 설치하고 가중치를 명시된 revision으로 phase4/checkpoint 및 simons_checkpoint에 준비한 뒤 아래 명령을 사용한다. 원천 hash 불일치 또는 기존 출력 경로가 있으면 중단한다.', '',
        '```bash', 'OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/rerun-2026-12-18/reproduce.py \\', '  --archive /path/to/public_prices.parquet --output research_outputs/rerun_NEW', '```', '',
        '실험군 확대는 대표성을 보장하지 않는다. 신규 독립 기간과 후보별 불확실성·데이터 권리를 검증하기 전 운영 승격을 권고하지 않는다.', '']
    (HERE / 'REPORT.md').write_text('\n'.join(lines))
    files = {str(p.relative_to(ROOT)): hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()
             for p in HERE.rglob('*') if p.is_file() and 'data' not in p.relative_to(HERE).parts
             and 'logs' not in p.relative_to(HERE).parts and '__pycache__' not in p.parts
             and not p.name.endswith('_ledger.csv') and not p.name.startswith(('operational_', 'controlled_history_'))
             and p.name != 'artifact_hashes.json'}
    (HERE / 'artifact_hashes.json').write_text(json.dumps(files, indent=2) + '\n')


if __name__ == '__main__':
    main()
