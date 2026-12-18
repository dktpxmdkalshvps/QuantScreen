# 일별 개발용 pilot — 2026-12-16

이 자료는 개발용 탐색 결과다. 이미 열람한 역사 기간과 생존 대형 성장주 편의 표본을 사용한다. 최종 holdout, 주 horizon 선택 근거, 후보 모델의 검정력 또는 공급원 동등성 증거로 사용할 수 없다.

## 실제 취득과 평가 단위

- Yahoo chart에서 QQQ·AAPL·MSFT·NVDA의 2018-01-01~2025-12-31 일봉을 실제 취득했다. 종목당 2,011개 NASDAQ 세션이며 결측/중복/잘못된 가격을 채우거나 조용히 제거하지 않았다.
- 평가 origin은 2019-03-04~2025-12-02, 각 contrast 1,699일이다. 4×1,699개의 독립 표본이 아니다. 날짜별로 종목 loss를 먼저 동일 가중 평균했다.
- Yahoo close를 분할 보정·배당 미재투자 가격으로 가정했다. 기업행위/독립 공급원 검증 전이며 현재 수정 vintage를 과거 당시 이용 가능했던 데이터로 간주할 수 없다.
- Naive(로그수익률 0), Drift(허용 학습 이력의 평균 일별 로그수익률×h), Ridge(고정 penalty=1)를 연결했다. lag 1/5/20 수익률·20일 변동성, 학습 내부 scaling, 튜닝 없음. 미래 label end가 cutoff 이후면 학습에서 제외한다.
- 모든 horizon의 평가 날짜만 공통으로 맞췄다. 학습 경계는 operational에서 horizon별 최신 허용 label을 사용하고, controlled_history에서 공통 20일 origin 경계를 추가한다. 두 모드를 합쳐 해석하지 않는다. 과거 close 확정 이후 label 이용 가능을 가정했으며 실제 과거 공급 지연을 복원하지 않았다.
- baseline끼리의 paired loss 분산을 추정했다. ARIMA·LightGBM 등 새 후보의 분산은 그 후보의 동일 일별 예측 ledger가 필요하다.

## 운용 모드 — Naive와 Ridge의 차이

| h | 날짜 수 | paired loss SD | baseline 평균 loss 대비 SD | ACF lag 1 | ACF lag h |
|---|---:|---:|---:|---:|---:|
| 1 | 1699 | 0.002604 | 0.172 | 0.095 | 0.095 |
| 5 | 1699 | 0.005733 | 0.170 | 0.637 | 0.145 |
| 7 | 1699 | 0.008087 | 0.202 | 0.818 | 0.214 |
| 20 | 1699 | 0.019797 | 0.281 | 0.904 | 0.005 |

## 공통 학습 이력 모드 — Naive와 Ridge의 차이

| h | 날짜 수 | paired loss SD | baseline 평균 loss 대비 SD | ACF lag 1 | ACF lag h |
|---|---:|---:|---:|---:|---:|
| 1 | 1699 | 0.002564 | 0.169 | 0.025 | 0.025 |
| 5 | 1699 | 0.005960 | 0.177 | 0.615 | 0.188 |
| 7 | 1699 | 0.008259 | 0.206 | 0.821 | 0.263 |
| 20 | 1699 | 0.019797 | 0.281 | 0.904 | 0.005 |

## 불확실성과 다음 판단

전체 24개 contrast의 SD, 1~60일 ACF, 연도별 SD, h/2h/4h circular block의 SD percentile 구간(400회, 고정 seed)을 `daily_pilot_summary.json`에 보관했다. 블록은 최소 horizon 이상인 민감도 격자이며, 특정 길이를 채택하거나 명목 95% coverage가 검증됐다는 뜻이 아니다. SD 추정치 자체에도 표본·regime·생존 편향의 불확실성이 있다. 모델/contrast가 바뀌면 다시 계산한다.

새 검정력 %나 주 horizon은 결정하지 않았다. 먼저 후보 모델의 날짜별 paired ledger를 만들고, 일별 loss의 꼬리·연도별 변동·ACF를 반영한 null 크기와 대립가설 검정력을 함께 보정해야 한다. 기존 40거래일 간격 진단은 일별 입력이나 사후 horizon 선택의 근거로 사용하지 않는다.

Tiingo 키는 없어 두 공급원 비교는 실행하지 않았다. `provider_check.py`는 같은 세션/종목·분할 중립 close CSV를 명시적으로 맞춘 뒤 일별 로그수익률 차이의 median/p95/max bps와 최대 차이 날짜를 계산한다. 상수 기준가 차이는 소거되지만 분할 단절은 검출한다. 수익률이 비슷해도 loss 분산 동등성은 따로 확인해야 하므로 동일 동결 runner를 양쪽 자료에 재실행해 paired loss SD/ACF와 기업행위 outlier를 비교한다. 데이터만 보고 허용오차를 사후 조정하지 않는다.

## 재현

원본 응답과 전체 예측 ledger는 gitignore된 `research_snapshots/`·`research_outputs/`에만 보관한다. 저장소에는 재현 코드·SHA manifest를 포함한 집계 결과만 추가했다. 재취득 시 공급원 정정으로 hash가 달라질 수 있다. 같은 snapshot 재실행은 새 output 경로를 사용한다.

```bash
OPENBLAS_NUM_THREADS=1 python experiments/forecast-benchmark/validation/daily_pilot.py \
  --fetch --snapshot research_snapshots/yahoo_daily_NEW \
  --output research_outputs/yahoo_daily_NEW
# --fetch 생략 시 기존 snapshot hash를 검증해 재사용. 기존 output 덮어쓰기 거부.
python experiments/forecast-benchmark/validation/provider_check.py \
  --yahoo-close MATCHED_YAHOO_CLOSE.csv --tiingo-close MATCHED_TIINGO_CLOSE.csv \
  --output NEW_PROVIDER_DIFFERENCE.json
```

집계 JSON의 provider 원본 SHA·close hash·script/design hash·환경 버전과 mode별 ledger hash가 이번 실행 증거다. 주 horizon·독립 최종 holdout·최종 block 길이는 여전히 미등록이다.

## 소비재 비교군 추가 — 2026-12-18

다음 실행의 고정 패널에 코카콜라(KO)를 추가한다: QQQ·AAPL·MSFT·NVDA·KO. 기존 개별 종목 패널에는 소비재 기업이 없었다. 사용자의 최종 선택에 따라 COST 대신 KO를 추가한다. KO는 NYSE 상장사이며 NASDAQ-100 구성 종목 실험과 구분하는 외부 소비재 비교 대상이다. QQQ는 유지한다.

위 표와 집계 JSON은 기존 4종목 실행 결과이며 KO 결과가 아니다. 5종목 결과는 아직 취득·평가하지 않았다. 새 snapshot과 output 경로로 전 종목을 다시 수집·평가해야 하며, 기존 snapshot·ledger·집계는 덮어쓰지 않는다. 기존 4종목 snapshot은 변경된 고정 패널 검사에서 거부된다. 같은 기간의 NYSE/NASDAQ 거래일 목록이 일치하는지 확인하고 불일치 시 자동 교집합 처리 없이 중단한다.

종목 추가로 날짜별 동일가중 평균의 구성이 바뀌므로 과거 4종목 집계와 새 5종목 집계의 차이를 모델 개선으로 해석하지 않는다. KO별 오차는 새 ledger에서 별도로 비교한다. 소비재 1종목 추가만으로 업종 대표성이나 NASDAQ-100 전체 일반화가 확보되지는 않는다.

## 7종목 확장 재실행 완료 — 2026-12-18

위 5종목 구성 제안 이후 사용자가 1~4차 전체 재실행을 요청해 SPY·QQQ·IWM·AAPL·MSFT·NVDA·KO 7종목으로 확대 실행했다. 일별 파일럿도 같은 7종목으로 완료했으며 기존 4종목 결과는 유지했다. 새 결과와 데이터 vintage 차이는 [통합 재실험 보고서](../../rerun-2026-12-18/REPORT.md), 집계는 [pilot/summary.json](../../rerun-2026-12-18/pilot/summary.json)을 확인한다.

## 현재 실험군: QQQ 제외 6종목 재실행 완료 — 2026-12-18

사용자 지시에 따라 QQQ를 제외하고 SPY·IWM·AAPL·MSFT·NVDA·KO 6종목으로 1~4차 및 일별 파일럿을 모두 다시 실행했다. 새 기본 파일럿 패널도 이 6종목이다. 이전 7종목 기록은 보존했다. [새 통합 보고서](../../rerun-2026-12-18-no-qqq/REPORT.md), [새 일별 집계](../../rerun-2026-12-18-no-qqq/pilot/summary.json)를 확인한다.
