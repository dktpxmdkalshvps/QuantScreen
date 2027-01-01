# QQQ 제외 전체 재실험

요구사항: SPY·IWM·AAPL·MSFT·NVDA·KO 6종목으로 1~4차 및 일별 파일럿을 실제 재실행한다. 기존 7종목 결과는 보존한다.

계획 및 작업: 동일 데이터 hash·모델 설정·평가 날짜로 새 출력 경로 실행, 새 결과에 QQQ가 없는지 검증, 원본 AAPL 재현 별도 유지, 여섯 종목 집계와 과거 결과의 공통 종목 일치 비교, 테스트·보고서·PR 갱신.

영향: 연구 코드와 문서만 변경. API 계약·운영 저장소·DB·배포·동기화 대상 앱 소스 변경 없음.

완료: 24개 모델 프로세스와 일별 파일럿 성공. 전 회차에서 새 대상이 6종목이며 QQQ가 없음을 확인했다. 공통 종목별 예측/오차는 이전 7종목 실행과 일치했다. 테스트 36개, compile, diff 및 원천/ledger hash 검사 통과. 결과는 experiments/rerun-2026-12-18-no-qqq/에 보관한다.

## 최신 main 재검증

2027-01-01 비교에서 main `a76b8f5` 대비 브랜치는 6커밋 앞서고 22커밋 뒤처져 있다.
양쪽에서 변경한 `experiments/forecast-benchmark/phase2/benchmark.py`와
`experiments/risk-benchmark/phase3/benchmark.py`의 병합 결과를 검토한다.
PR CI의 기본 checkout은 병합 후보를 검사한다. 최신 실행의 checkout SHA와
base SHA 및 실험 테스트 결과를 확인한 후 병합 여부를 판단한다.
기존 실험 결과는 재실행하지 않았으며 운영 설정은 변경하지 않는다.
