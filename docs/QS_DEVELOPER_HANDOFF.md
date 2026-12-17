# QuantScreen 개발·운영·연구 인수인계서

- 문서 버전: 1.2
- 2026-12-17 갱신: 병합 반영(통합 #9·#10, QS_render #4), 중복 사본 삭제, 동기화 드리프트 자동 검사 추가, 운영 HTTP 재실측
- 리뷰 반영: 2026-12-16 KST. 통계 수치의 사용 제한, 사후 선택 기록, 표본 한계, 운영 차단/동기화 가드 PR을 보완했다. 아래 2026-12-15 운영 스냅샷은 역사 기록이며 현재 차단 완료를 뜻하지 않는다.
- 상태 확인 기준: 2026-12-17 18:20 KST 공개 HTTP 응답 재조회, 2026-12-17 GitHub PR·브랜치·워크플로 조회
- 문서 생성 시각: 2026-12-15T18:49:07+09:00 (2026-12-17 갱신)
- 대상: 새 공동개발자, 코드 리뷰어, 운영 인수자
- 범위: QuantScreen, QS_front, QS_render 및 이 세션에서 확인한 예측 연구·데이터 파이프라인
- 원칙: **코드 구현, 테스트 통과, 병합, 실제 배포, 실제 데이터 취득은 서로 다른 상태다.**
- 이 문서는 특정 시점의 스냅샷이다. 이후 상태는 아래 SHA·PR·CI 링크를 다시 조회한다. 비밀키·실제 DB 접속 문자열·개인정보는 포함하지 않는다.

## 목차

1. [처음 읽을 요약](#1-처음-읽을-요약)
2. [저장소와 실제 서비스](#2-저장소와-실제-서비스)
3. [Git·PR·CI 스냅샷](#3-gitprci-스냅샷)
4. [개발 이력과 결정 변경](#4-개발-이력과-결정-변경)
5. [구조와 파일 안내](#5-구조와-파일-안내)
6. [운영 API와 데이터 표시](#6-운영-api와-데이터-표시)
7. [DB 스키마·마이그레이션·백업](#7-db-스키마마이그레이션백업)
8. [수집 파이프라인](#8-수집-파이프라인)
9. [예측 대상과 baseline](#9-예측-대상과-baseline)
10. [Walk-forward·검정력·횡단 상관](#10-walk-forward검정력횡단-상관)
11. [기존 실험의 해석](#11-기존-실험의-해석)
12. [로컬 실행과 재현](#12-로컬-실행과-재현)
13. [환경변수·권한·접근 인계](#13-환경변수권한접근-인계)
14. [배포·동기화·롤백](#14-배포동기화롤백)
15. [알려진 문제와 미확인 사항](#15-알려진-문제와-미확인-사항)
16. [다음 작업과 완료 기준](#16-다음-작업과-완료-기준)
17. [공동개발 절차](#17-공동개발-절차)
18. [근거·문서 유지관리](#18-근거문서-유지관리)

## 1. 처음 읽을 요약

**리뷰 후 우선순위:** 공개 쓰기 경로와 시작 시 스키마 변경, 삭제 동기화의 위험을 먼저 해소한다. [QS_render #2](https://github.com/dktpxmdkalshvps/QS_render/pull/2)는 쓰기 요청을 DB 접근 전에 405로 차단하고 자동 시작 마이그레이션을 제거하는 수정이다. [통합 #12](https://github.com/dktpxmdkalshvps/QuantScreen/pull/12)는 같은 런타임 수정과 기본 dry-run/자동 삭제 금지 가드를 포함한다. **두 PR은 2026-12-16에 모두 병합됐다**(QS_render #2 → `21cf554`, 통합 #12 → `4400670`). 2026-12-17 18:20 KST 운영 실측에서 `GET /health`는 200(`database: ok`), `POST /`는 405 `PUBLIC_WRITES_DISABLED`로 응답했다.

2026-12-16과 2026-12-17에 `GET /openapi.json`을 재조회한 결과 관리용 POST 4개가 여전히 security 요구사항 없이 선언되어 있다. 즉 **런타임에는 405로 막히지만 계약 문서에는 쓰기 경로가 남아 있다.** 외부 게이트웨이의 별도 차단 여부는 확인하지 않았고, 유효한 운영 POST를 전송해 시험하지도 않았다(405 응답만 확인).


QuantScreen은 테마별 주식 스크리닝·시장지수·일정·종목 상세와 예측 연구를 포함한 프로젝트다. 초기 코스피100 수급 스캐너 구상에서 **NASDAQ-100 중심의 일봉 기반 예측 검증**으로 개발 우선순위가 이동했다. 현재 예측 서비스가 완성되어 운영 중인 것은 아니다. 모든 과거 대화나 비공개 플랫폼 로그를 전수 조사한 문서는 아니며, 확인 가능한 Git 이력·현재 코드·이 세션의 결정과 미확인 사항을 인수 범위로 정리했다.

인수자가 먼저 알아야 할 사실:

1. `QuantScreen`은 통합 리뷰·연구 저장소다. 실배포 연결은 **프론트 QS_front → Vercel, 백엔드 QS_render → Render**로 분리되어 있다. 통합 저장소 병합만으로 운영 화면이 바뀌지 않는다.
2. 배포용 두 저장소의 샘플 제거 PR #1은 모두 병합됐다. 재조회한 운영 API는 현재 빈 데이터/`DATA_UNAVAILABLE`을 반환한다. 이는 최신 데이터가 채워졌다는 의미가 아니라 **샘플을 실제 값처럼 보여주지 않도록 수정한 상태**다.
3. 통합 저장소의 샘플 제거 PR #9(2026-12-17 13:06 KST 병합)와 예측 연구 PR #10(2026-12-17 13:27 KST 병합)이 모두 병합됐다. 통합 `main`은 `a44e73e`이며, 이전 샘플 API는 `main`에서 제거됐다.
4. NASDAQ 수집·2년 백필 코드는 통합 `main`에 있지만, DB 적재 대상은 **일회용 CI DB로 제한**된다. 실제 운영 수집 스케줄을 활성화하지 않았다.
5. Tiingo 수집 경로는 PR #10에 구현되어 있으나 이 실행 환경에 키가 없어 **실제 Tiingo 취득·공급원 교차 검증은 미실행**이다. 유료 구독도 시작하지 않았다.
6. 예측 연구의 우선순위는 공급원 교체보다 **평가 명세·검정력·Naive/Drift/Ridge 기준선·누수 검증**이다. 최종 평가기는 아직 통합되지 않았다.
7. 병합된 #9·#10의 검증 근거는 각 PR head의 CI다(3.2). 병합 커밋 자체를 검사한 실행은 없고, CI는 합성 fixture와 저장된 연구 자료를 이용하므로 실제 데이터 품질·운영 백업·모델 수익성을 증명하지 않는다.
8. 디자인 개선은 보류했다. 정확한 데이터와 검증 체계를 먼저 완성한다.

## 2. 저장소와 실제 서비스

모든 GitHub 소유자는 `dktpxmdkalshvps`다. 공동개발자와 역할 분담은 아직 지정하지 않았다.

| 저장소 | 역할 | 실제 배포와의 관계 | 원격 main SHA |
|---|---|---|---|
| [QuantScreen](https://github.com/dktpxmdkalshvps/QuantScreen) | 통합 소스·문서·CI·연구·수집 코드 | 현재 운영의 직접 배포 원본 아님 | `a44e73e746c697d106fa2b8f93a45c85f016b45a` |
| [QS_front](https://github.com/dktpxmdkalshvps/QS_front) | Next.js 프론트 | Vercel 배포용 | `90f77118be4fa700021a7c34dad608fd6d4e7bb5` |
| [QS_render](https://github.com/dktpxmdkalshvps/QS_render) | FastAPI 백엔드 | Render 배포용 | `ca657480e040207cf401147af68af11e63a36406` |

SHA는 2026-12-17 `git ls-remote --heads origin`으로 재조회한 값이다. QS_render `main`은 12-17 13:27 KST에 병합된 #4(운영 스키마 호환 revert)이고, QS_front `main`은 12-15 #1 병합 그대로다.

### 공개 HTTP 재확인 결과

2026-12-17 18:20 KST에 동일 경로를 다시 조회한 결과다. 아래 2026-12-15 관찰은 역사 기록으로 함께 둔다.

| 주소/경로 | 2026-12-17 관찰 | 해석 |
|---|---|---|
| [프론트](https://qs-front-psi.vercel.app/) | HTTP 200 | 접속 가능. 브라우저 인터랙션 전체 재검증은 아님 |
| [이전 별칭](https://qsscreen.vercel.app/) | HTTP 404 | 유효한 서비스 주소로 안내하지 말 것. README에서는 별칭 표기를 정리했다 |
| [백엔드 health](https://quant-backend-e82y.onrender.com/health) | HTTP 200, `database: ok`, `app_env: production` | DB `SELECT 1` 성공. 스키마·백업 성공을 의미하지 않음 |
| `POST /` | HTTP 405 `{"code":"PUBLIC_WRITES_DISABLED"}` | 공개 쓰기 차단이 런타임에 실제로 작동 |
| `/openapi.json` | POST 4개(`/api/stocks`, `/api/themes/{theme_key}/snapshots`, `/api/market-calendar`, `/api/refresh-runs`)가 security 없이 선언 | 경로 계약에 관리용 쓰기가 남아 있음. 런타임 차단과 별개 |
| `/api/stocks?limit=5` | HTTP 200, KRX/NASDAQ 혼재 종목 반환 | registry가 여전히 NASDAQ-100 전체가 아님 |
| `/market/banner` | HTTP 200, 빈 배열, `dataStatus: unavailable` | 실제 지수/환율 공급 미연결 |
| `/theme/growth_momentum` | HTTP 200, `stocks: []`, `dataStatus: unavailable` | 검증된 스크리닝 결과 미연결 |
| `/market/calendar?days=10` | HTTP 200, `data: []` | 출처 없는 일정 미표시 |
| `/stocks/AAPL?period=1y` | HTTP 503 `DATA_UNAVAILABLE` | 검증 데이터가 없으면 값을 생성하지 않음 |
| `/analysis/AAPL/technical` | HTTP 503 `DATA_UNAVAILABLE` | 동일 |
| `/analysis/AAPL/forecast?model=both&days=7` | HTTP 503 `DATA_UNAVAILABLE` | 동일 |

2026-12-15 관찰은 위와 같았다. 바뀐 것은 `POST /`의 405 확인과 별칭 주소의 404 재확인이다. 다만 Vercel/Render 관리화면에서 **실제 배포 커밋 SHA·리소스 ID·자동배포 설정**을 조회한 것은 아니므로, QS_render `main` `ca65748`이 운영에 배포된 SHA라고 단정하지 않는다. 405 동작은 그 코드가 최소한 배포되어 있음을 보여주는 근거로만 쓴다.

운영 DB의 실제 서비스 제공자·버전·현재 플랜·접속 문자열은 이번 작업에서 조회하지 않았다. 저장소 `render.yaml`은 Render PostgreSQL을 선언하지만 실제 환경변수의 현재 연결 대상까지 증명하지 않는다.

## 3. Git·PR·CI 스냅샷

이 인계 문서는 별도의 `docs/developer-handoff` 브랜치에서 작성했다. 아래 스냅샷은 문서 브랜치를 만들기 전 조회한 제품·연구 브랜치 상태다. 문서 작성 자체는 main 병합이나 서비스 배포를 수행하지 않는다.

### 3.1 병합된 변경과 열린 변경

2026-12-17 조회 기준으로 **세 저장소 모두 열린 PR이 0건**이다. 2026-12-16~17에 병합된 PR은 아래와 같다.

| 저장소/PR | 브랜치 | 병합 시각(KST) | 병합 커밋 |
|---|---|---|---|
| [QuantScreen #12](https://github.com/dktpxmdkalshvps/QuantScreen/pull/12) | `fix/safe-snapshot-sync` | 2026-12-16 12:29 | `4400670` |
| [QuantScreen #11](https://github.com/dktpxmdkalshvps/QuantScreen/pull/11) | `docs/developer-handoff` | 2026-12-16 12:30 | `7490ca9` |
| [QuantScreen #9](https://github.com/dktpxmdkalshvps/QuantScreen/pull/9) | `fix/verified-market-data` | 2026-12-17 13:06 | `9243ac0` |
| [QuantScreen #10](https://github.com/dktpxmdkalshvps/QuantScreen/pull/10) | `feat/forecast-research-data` | 2026-12-17 13:27 | `a44e73e` |
| [QS_render #2](https://github.com/dktpxmdkalshvps/QS_render/pull/2) | `fix/readonly-runtime` | 2026-12-16 12:27 | `21cf554` |
| [QS_render #3](https://github.com/dktpxmdkalshvps/QS_render/pull/3) | 수집·마이그레이션 포팅 | 2026-12-17 11:23 | `e327d4f` |
| [QS_render #4](https://github.com/dktpxmdkalshvps/QS_render/pull/4) | 운영 스키마 호환 revert | 2026-12-17 13:27 | `ca65748` |

이전 표에 "열린 초안"으로 적혔던 #9·#10은 병합됐다. #10의 연구 코드(수집·재현·검정력 실험)는 이제 통합 `main`에 있고, #9의 public-data 테스트도 `main`에 들어왔다. 다만 **병합과 실제 운영 배포·실데이터 취득은 여전히 다르다**. QS_render #3이 올린 가격 테이블 마이그레이션은 #4에서 운영 스키마(`202605150001`) 호환을 위해 되돌려졌다(7절 참조).

2026-12-15 head 기준 CI는 아래 3.2에 역사 기록으로 남긴다. 병합된 코드의 검증 근거는 각 PR head의 체크이며, 병합 커밋 자체를 검사한 실행은 없다(`Verify`는 `pull_request`·`workflow_dispatch` 트리거만 갖는다).

2026-12-16 보완 수정의 CI 증거(배포 증거 아님):

| 대상 head | 확인한 CI | 결과 |
|---|---|---|
| QS_render #2 `29567b1d273e5922a2c57fe939f7b25b3a6a57dd` | [Public data integrity 49701894372](https://github.com/dktpxmdkalshvps/QS_render/actions/runs/49701894372) | 성공 |
| 통합 #12 `10d59e59ccaaf33ae04caeb38346019c55196aa9` | [Safe snapshot sync 49701895914](https://github.com/dktpxmdkalshvps/QuantScreen/actions/runs/49701895914), [Verify 49701895843](https://github.com/dktpxmdkalshvps/QuantScreen/actions/runs/49701895843) | 성공 |
| 연구 #10 `05991c3a7895e8d2e671bb5aa5ba4fbd343a9f2f` | [Forecast research data integrity 49702388217](https://github.com/dktpxmdkalshvps/QuantScreen/actions/runs/49702388217) | 성공. 별도 Verify는 조회 시 진행 중 |

### 3.2 2026-12-15 head 기준 CI — 과거 검증 기록

| 대상 | 실행 | 결과 |
|---|---|---|
| 연구 #10, `879e581…` | [Verify 49509929267](https://github.com/dktpxmdkalshvps/QuantScreen/actions/runs/49509929267) | 성공: 프론트 빌드, 백엔드, 추적 파일 점검, Phase 2, PostgreSQL 16·18 적재/백업/복원 |
| 연구 #10, `879e581…` | [Forecast research data integrity 49509929264](https://github.com/dktpxmdkalshvps/QuantScreen/actions/runs/49509929264) | 성공: pipeline·기존 결과·Phase 2·power/design 테스트 |
| 통합 #9, `00db3d3…` | [Verify 49438744666](https://github.com/dktpxmdkalshvps/QuantScreen/actions/runs/49438744666) | 성공 |
| 프론트 수정, `1007c75…` | [Data display validation 49438850085](https://github.com/dktpxmdkalshvps/QS_front/actions/runs/49438850085) | 성공 |
| 백엔드 수정, `c1f8ca4…` | [Public data integrity 49438754875](https://github.com/dktpxmdkalshvps/QS_render/actions/runs/49438754875) | 성공 |

배포용 두 CI는 병합 전 feature head를 검사했다. 병합 커밋 자체의 CI·런타임 배포 상태와는 구분한다. 과거 PostgreSQL CI에는 실패 후 수정된 실행도 있다. 최신 성공 실행을 위에 기재했으며 실패 이력이 없다고 표현하지 않는다.

### 3.3 남아 있는 원격 브랜치

2026-12-17 `git ls-remote --heads origin` 조회 결과는 다음과 같다.

| 저장소 | 남아 있는 브랜치 |
|---|---|
| QuantScreen | `main`(`a44e73e`), `feature/research-forecast-contract-v1`(#2 닫힘·미병합) |
| QS_render | `main`(`ca65748`) |
| QS_front | `main`(`90f7711`) |

2026-12-15에 나열했던 병합 완료 브랜치(`ci/*`, `feat/nasdaq-*`, `experiment/*`, `fix-package-json-*` 등)와 배포용 두 저장소의 `fix/verified-market-data`는 이후 삭제됐다. 아래 표는 그때의 이력 기록이다.

| 브랜치 | 연결 이력 |
|---|---|
| `ci/phase2-forecast-validation` | #3 병합 |
| `ci/postgres-integration-restore` | #5 병합 |
| `experiment/bolt-dlinear-cpu` | #4 병합 |
| `feat/nasdaq-session-pipeline` | #6 병합 |
| `feat/nasdaq-research-ingestion` | #7 병합 |
| `feat/nasdaq-historical-backfill` | #8 병합 |
| `feature/research-forecast-contract-v1` | #2 닫힘, **미병합** |
| `fix-package-json-2499125539509293893` | #1 병합 |

배포용 두 저장소에는 이제 `main`만 남아 있다. 병합된 feature 브랜치도 삭제됐다(2026-12-17 확인). 브랜치 목록은 이후 변할 수 있으므로 최신 목록은 `git ls-remote --heads origin`으로 조회한다.

GitHub 조회 결과 위 브랜치의 `protected`는 false였다. 이는 모든 ruleset/조직 정책까지 검사했다는 뜻은 아니다. 공동개발 시 main 직접 push 방지와 필수 CI/리뷰 정책을 별도 설정할 필요가 있다. 이 작업에서 보호 규칙은 변경하지 않았다.

### 3.4 2026-12-15 세션의 로컬 작업본 주의

| 로컬 작업본 | 관찰 상태 |
|---|---|
| QuantScreen 연구 작업본 | 브랜치 `feat/forecast-research-data`, 로컬 HEAD `8ef4e651e0333ab710c0ce6f091646a028526a93`, 추적 변경 없음 |
| 같은 연구 브랜치의 원격 | HEAD `879e581…`. 로컬과 커밋 SHA는 다르지만 양쪽 tree는 `8ef363af8dfd08a129a845c7278c44fc88ac77d1`로 같음 |
| QS_front 로컬 | 예전 main `c3c14c9…` 위에 수정·미추적 파일이 남음. 원격 main은 이미 더 최신 |
| QS_render 로컬 | 예전 main `469fffb…` 위에 수정·미추적 파일이 남음. 원격 main은 이미 더 최신 |

SHA가 다른 이유는 CLI push 인증이 없어 연결된 GitHub 도구로 동일 파일 트리의 커밋을 별도로 만들었기 때문이다. 로컬 변경이 유실되었다는 뜻도, 로컬 커밋이 원격에 그대로 존재한다는 뜻도 아니다.

배포용 작업본의 실제 앱 파일은 fetch한 최신 main과 일치했고, Git에서 미추적으로 보이는 workflow·문서·테스트가 원격에는 이미 추적되어 있었다. 기존 작업본에 무작정 `git pull`하면 미추적 파일 충돌이 날 수 있다. **인수자는 새 clone을 기준으로 시작하는 것이 명확하다.** 기존 작업본에서 `reset --hard`, `clean -fd`, 강제 push를 하지 않는다.

## 4. 개발 이력과 결정 변경

### 4.1 GitHub로 확인된 이력

| 시기(KST) | PR/변경 | 결과·현재 의미 |
|---|---|---|
| 2026-04-13 | [통합 #1](https://github.com/dktpxmdkalshvps/QuantScreen/pull/1) 의존성 수정 | 존재하지 않는 패키지 제거, 병합 |
| 2026-11-26 | [#2](https://github.com/dktpxmdkalshvps/QuantScreen/pull/2) 연구 예측 계약 | 닫힘·미병합. 이 PR의 설계를 main 기능으로 간주하지 말 것 |
| 2026-11-26 | [#3](https://github.com/dktpxmdkalshvps/QuantScreen/pull/3) Phase 2 CI | 병합, 시간 경계·누수 테스트 자동화 |
| 2026-12-11 | [#4](https://github.com/dktpxmdkalshvps/QuantScreen/pull/4) CPU 후보 실험·보고서 | 병합, Bolt/DLinear/Simons 등 기존 결과 정리 |
| 2026-12-13 | [#5](https://github.com/dktpxmdkalshvps/QuantScreen/pull/5) PostgreSQL CI | 병합, 일회용 DB 적재·dump/restore 검증 |
| 2026-12-13 | [#6](https://github.com/dktpxmdkalshvps/QuantScreen/pull/6) 장 시작/마감 수집 기반 | 병합, 달력·일봉/시초 구분. 실제 운영 스케줄 미활성 |
| 2026-12-13 | [#7](https://github.com/dktpxmdkalshvps/QuantScreen/pull/7) 구성 종목 manifest·연구 적재 | 병합, 승인된 CSV가 입력. 실제 현행 목록은 미제공 |
| 2026-12-13 | [#8](https://github.com/dktpxmdkalshvps/QuantScreen/pull/8) 2년 백필 | 병합, 기업행위 필드·체크포인트·부분 실패·재개 |
| 2026-12-15 | 배포용 두 #1, 통합 #9 | 샘플 수치를 실제 데이터처럼 제공하던 문제 수정. 배포용은 12-15 병합, 통합 #9는 12-17 13:06 병합 |
| 2026-12-15 | 통합 #10 | Tiingo 연구 입력, 기존 예측 재검증, 검정력·평가 목적 분리 보완. 12-17 13:27 병합 |
| 2026-12-16 | [통합 #12](https://github.com/dktpxmdkalshvps/QuantScreen/pull/12) | 안전한 스냅샷 브리지·런타임/스키마 소유권 명시. `rsync --delete` 제거, 기본 dry-run. 병합 |
| 2026-12-16 | [QS_render #2](https://github.com/dktpxmdkalshvps/QS_render/pull/2) | 공개 API 읽기 전용화(GET/HEAD/OPTIONS 외 405 `PUBLIC_WRITES_DISABLED`), 기동 시 자동 마이그레이션 제거, 스키마 게이트 `202605150001`. 병합 |
| 2026-12-16 | [통합 #11](https://github.com/dktpxmdkalshvps/QuantScreen/pull/11) | 개발·운영·연구 인수인계서 v1.1. 병합 |
| 2026-12-17 | [QS_render #3](https://github.com/dktpxmdkalshvps/QS_render/pull/3) | NASDAQ 수집·가격 마이그레이션 포팅(일회용 DB 검증). 병합 |
| 2026-12-17 | [QS_render #4](https://github.com/dktpxmdkalshvps/QS_render/pull/4) | 운영 스키마(`202605150001`) 호환 revert. 마이그레이션은 배포 레포에서 제거되고 통합 저장소에만 남았다. 병합 |
| 2026-12-17 | 통합 정리 PR | 중복 사본 32개(`backend/backend/`, `.github/.github/`) 삭제, README·인수인계서 현행화, `Sync drift` 자동 검사 추가. 이 문서 v1.2가 그 PR에 포함된다 |

### 4.2 대화에서 결정했지만 구현 완료와 다른 사항

- 이전 수급 스캐너 대상은 코스피100이었으나 이후 NASDAQ-100으로 변경했다. 미국 시장에는 한국식 기관/외국인 수급 변수를 그대로 적용하지 않는다.
- 기존 장 시작·장 마감 두 번 업데이트 계획과 **예측용 일봉 확정 후 한 번 수집**을 분리했다. 장중·분봉 데이터 구매는 우선순위에서 제외했다.
- 사이트 디자인을 먼저 고치려던 작업은 데이터 정확성 문제 때문에 보류했다.
- 공개 API 연결이 성공하더라도 데이터가 진짜 시장 관측인지 따로 검증해야 한다는 원칙을 확정했다.
- Yahoo만 사용해야 할 이유는 없다. Tiingo는 연구용 대안 adapter를 만든 것이며 최종 공급원으로 실증 선정한 것이 아니다.
- 공급원 선택보다 walk-forward 구조와 세 baseline이 먼저다. 모델 운용 추정과 공통 이력 통제 실험은 별도다.
- 공개 가격 예측·추천·유료화 여부는 확정하지 않았다. 현재 개발 범위는 비공개 연구이며 데이터 재배포 조건과 서비스 형태별 법률 검토는 미완료다.

## 5. 구조와 파일 안내

| 영역 | 주요 경로 | 용도·범위 |
|---|---|---|
| 프론트 | `frontend/app/`, `frontend/components/`, `frontend/lib/` | Next.js App Router, 표·검색·모달·차트, API client와 상태 |
| 백엔드 | `backend/app/main.py`, `routers/`, `models.py`, `schemas.py` | FastAPI·SQLAlchemy·Pydantic. 실제 실행 root는 `backend/` |
| DB | `backend/alembic/versions/` | 추가형 마이그레이션 3개 |
| 원래 연구 수집 | `pipeline/market_pipeline.py`, `universe.py`, `backfill.py` | Yahoo 연구·CI 제한 적재 |
| 새 연구 입력 | `pipeline/tiingo_research.py`, `forecast_replay.py` | 12-17 #10 병합으로 `main`에 있음. 로컬 연구 snapshot·재현 |
| 기본 예측 실험 | `experiments/forecast-benchmark/benchmark.py` | 오래된 AAPL 7거래일 경로 실험 |
| Phase 2 | `experiments/forecast-benchmark/phase2/` | 4개 자산·terminal close·다중 horizon |
| 후보 모델 | `experiments/forecast-benchmark/phase4/` | CPU 모델 비교, 기존 PATH 결과와 별도 terminal replay |
| 리스크 실험 | `experiments/risk-benchmark/phase3/` | 미래 변동성·최대낙폭. 가격 예측과 별도 타깃 |
| 새 평가 설계 | `experiments/forecast-benchmark/validation/` | #10. power 실험, 날짜 단위 집계, 경계/Ridge primitive·테스트 |
| PostgreSQL 통합 | `tests/postgres_integration.py`, `pipeline/*integration.py` | CI 전용 적재·백업/복원 |
| public 데이터 테스트 | `tests/test_public_data.py` | 12-17 #9 병합으로 `main`에 있음. 배포 백엔드에도 병합 완료 |
| 동기화 검사 | `scripts/check_sync_drift.py`, `scripts/sync_drift_allow.txt`, `tests/test_sync_drift.py`, `.github/workflows/sync-drift.yml` | 12-17 추가. 드리프트 자동 검사와 의도적 차이 목록 |
| CI | `.github/workflows/verify.yml`, `forecast-research.yml`, `safe-sync.yml`, `sync-drift.yml` | 네 워크플로 모두 `main`에 있다 |
| 기존 운영 문서 | `docs/`, `SYNC_MANIFEST.md` | `SYNC_MANIFEST.md`는 12-17 현행화. 다른 문서는 일부가 현재 상태보다 오래됨 |

### 중복 경로

**2026-12-17에 중복 사본 32개를 삭제했다.** `backend/backend/` 31개 파일과 `.github/.github/workflows/verify.yml` 1개다. 삭제 전에 31개 파일 모두 `backend/` 본체에 같은 이름의 파일이 있는 것을 확인했다. 같은 내용 21개는 그대로 사라졌고, 나머지는 `backend/` 쪽이 더 새로운 버전이었다(`app/main.py`·`app/routers/compat.py`·`start.sh`가 구버전, `app/read_only.py`·`app/schema_check.py`와 구 마이그레이션 2개는 사본에 없었다).

`.github/.github/workflows/verify.yml`은 정상 workflow root가 아니라 GitHub이 실행하지 않는 죽은 파일이었고, 내용은 현재 `.github/workflows/verify.yml`의 옛 부분집합이었다. 새 코드는 `backend/app/`와 `.github/workflows/`를 기준으로 작성한다.

이 정리는 일회성으로 끝나지 않는다. `scripts/check_sync_drift.py`는 `backend/backend/`·`.github/.github/` 같은 중첩 사본을 파일 단위로 드리프트로 보고하고, `Sync drift` 워크플로가 이를 매번 검사한다. 과거 `docs/changes/risk-phase3/PLAN.md`의 “중복 경로가 없다”는 기록은 당시 checkout 기준의 역사 기록이다.

`experiments/forecast-benchmark/requirements.lock.txt`는 현재 0바이트다. 의존성 잠금/환경 재현 근거로 사용할 수 없다. 자동 삭제도 하지 않았다.

## 6. 운영 API와 데이터 표시

### 6.1 공개 호환 API

| 경로 | 배포용 main의 현재 계약 |
|---|---|
| `GET /health` | DB 연결 확인 |
| `GET /market/banner` | 실제 저장된 지수/환율 경로가 없어 빈 배열과 unavailable |
| `GET /market/calendar?days=10` | 출처 없는 legacy 일정은 미표시, 빈 배열 |
| `GET /theme/{theme_key}` | 검증된 재무·점수 생성기 미연결로 빈 목록·unavailable. 알 수 없는 theme은 404 |
| `GET /stocks/{ticker}?period=1y` | 지원 미국 종목 + 승인 source의 저장 일봉만 조회. 데이터/테이블/설정 부재 시 503 |
| `GET /analysis/{ticker}/technical` | 검증된 계산 경로가 없어 503 |
| `GET /analysis/{ticker}/forecast` | 검증된 추론 경로가 없어 503. 잘못된 horizon은 422 |

종목 상세의 `QS_PUBLIC_PRICE_SOURCE`는 기본 비활성이다. source가 `fixture`, `portfolio`, `sample`로 시작하면 차단한다. 설정값에 해당하는 실제 `daily_prices`만 읽는다. DB에 승인된 데이터가 없으면 설정만 바꿔도 가격이 나오지 않는다. 종목 상세는 `stocks` registry의 알려진 NASDAQ/NYSE/AMEX 종목인지도 검사하므로 일봉만 적재하고 registry를 갱신하지 않으면 404가 날 수 있다. 문자열 설정 자체가 데이터 이용 허가를 만들어주지는 않는다.

상세 결과는 `source`, `sessionDate`, `lastUpdated`(관측시각), `priceType=unadjusted_daily_close`, `dataStatus=historical`을 포함한다. 재무지표·시가총액·위험점수·테마점수·기업행위 미검증 등락률을 임의 생성하지 않는다. 오래된 거래일이면 그 날짜가 보인다. 아직 “최근 거래일이어야 한다”는 완전한 stale-data 운영 기준까지 구현된 것은 아니다.

`ApiResponse.timestamp`는 응답 생성시각이고 가격 기준일이 아니다. `status=ok`여도 `dataStatus=unavailable`일 수 있다. 이를 데이터 취득 성공으로 세면 안 된다.

프론트는 샘플 지수·환율·가상 일정 fallback, 렌더 시각의 `Last updated`, `Live` 표시를 제거했다. 없는 값은 unknown/unavailable로 처리한다. 검색·필터·정렬·상세 UI의 존재는 실제 데이터 공급을 의미하지 않는다.

### 6.2 legacy CRUD와 접근제어 확인 필요

`/api/stocks`, `/api/themes/{theme_key}/snapshots`, `/api/market-calendar`, `/api/refresh-runs`의 기존 읽기/쓰기 라우트는 public 호환 API와 별개다. 샘플 제거 수정은 이 CRUD를 삭제하거나 인증을 추가하지 않았다.

2026-12-16 수정 전 main 코드에서 해당 POST 라우트에 별도 사용자 인증 dependency가 보이지 않는다. CORS는 인증이 아니다. [QS_render #2](https://github.com/dktpxmdkalshvps/QS_render/pull/2)는 모든 비조회 HTTP method를 DB 접근 전에 405 `PUBLIC_WRITES_DISABLED`로 막는 미들웨어를 추가했고, 2026-12-17 18:20 KST 운영 `POST /` 실측에서 405가 확인됐다. 따라서 **운영에서는 현재 쓰기가 거부되는 것을 관찰했다.**

남은 간극은 계약 문서다. 같은 날 조회한 `/openapi.json`에는 위 POST 4개가 security 요구사항 없이 여전히 선언되어 있다. 런타임 차단이 우회되거나 미들웨어가 제거되면 무인증 쓰기 경로가 그대로 노출된다는 뜻이므로, OpenAPI에서 관리용 라우트를 분리하거나 인증을 선언하는 일은 별도 과제로 남긴다. 이번 작업에서 실제 데이터 변경을 일으키는 POST를 시험하지 않았다(405 응답만 확인).

## 7. DB 스키마·마이그레이션·백업

| 테이블 | 핵심 용도/키 |
|---|---|
| `stocks` | ticker unique, name·market·sector·시각. 기존 샘플 종목 15개 보존이 과거 작업 조건이며 이번 GET 목록에서도 15개 확인 |
| `theme_snapshots` | ticker FK, theme·score·rank·source·JSON payload·생성시각 |
| `market_calendar` | `(market,date)` unique, 개장 여부·note |
| `refresh_runs` | job·status·message·시작/완료 로그 |
| `opening_bars` | `(ticker,session_date,source)` unique, 시초 5분봉 관측 |
| `daily_prices` | 같은 unique 키, OHLCV·관측/취득시각·source·수정종가·기업행위 |
| `backfill_checkpoints` | `(run_key,ticker)` unique, 요청 범위·source·row_count·완료시각 |

| Alembic revision | 내용 |
|---|---|
| `202605150001` | stocks/theme/calendar/run 초기 스키마 |
| `202612130001` | opening_bars·daily_prices, OHLCV/시각 제약 |
| `202612130002` | adjusted_close·dividends·stock_splits·capital_gains·checkpoint |

위 2개 가격 마이그레이션은 2026-12-17 현재 **통합 저장소에만** 있다. QS_render #3이 잠시 올렸지만 #4가 운영 스키마(`202605150001`) 호환을 위해 되돌렸고, 그 사실은 `scripts/sync_drift_allow.txt`의 `extra` 항목 2건으로 명문화되어 있다. 따라서 운영 DB가 가격 테이블을 갖고 있다고 추정하지 않는다. 운영 public API에 조회 코드가 생겼어도 운영 DB에 값이 있는지는 별도 확인 대상이다.

### 백업 상태를 혼동하지 말 것

- PG16/18 CI는 합성 데이터로 dump → 독립 DB restore → 스키마·전체 행·시퀀스·API를 검증했다.
- 이 성공은 **운영 DB 백업 파일이 있다는 증거가 아니다.** 이번 작업에서 운영 backup URI·시각·체크섬·복원 결과를 확보하지 않았다.
- 운영 DB 교체·마이그레이션·seed·백필 적재 전에는 운영 연결 대상을 식별하고 별도 백업과 복원 검증을 먼저 확보한다. 기존 종목 보존과 백업 실패 시 변경 중단이라는 사용자 조건을 유지한다.
- 배포용 main과 통합 main의 `backend/start.sh`에는 2026-12-17 현재 `alembic upgrade head`가 없다. 웹 시작은 스키마를 바꾸지 않고, 마이그레이션은 별도 검토 후 실행하는 것이 계약이다. 운영 `POST /` 405는 #2의 런타임 코드가 배포됐다는 근거이고, #2가 같은 변경에서 시작 스크립트의 마이그레이션 실행을 제거했다. 다만 Render 관리화면의 배포 SHA를 조회해 start 명령을 직접 확인한 것은 아니므로, **다른 배포 경로**로 시작 명령이 override 되어 있지 않다는 것까지 확정하진 않는다. 운영 배포가 스키마 변경을 수반할 수 있으므로 “코드 배포만”이라고 가정하지 않는다.
- seed는 샘플을 넣는 도구다. 최신 시세 수집기가 아니다. 공개 화면을 채우려고 운영 seed를 다시 실행하지 않는다.

## 8. 수집 파이프라인

### 8.1 원래 NASDAQ 장 시작/마감 수집

- 시장 달력: `pandas-market-calendars`, NASDAQ, `America/New_York`.
- 기존 슬롯: 정규장 시작 후 20분, 장 종료 후 20분. 조기 폐장·휴일·DST 구분.
- opening은 첫 완성 5분봉이며 시가 경매 quote가 아니다.
- 구성 종목은 승인된 `Symbol` 열의 CSV → 유효일·source·입력 SHA-256을 가진 manifest. 종목 수는 복수 클래스 때문에 100~110개 허용.
- QQQ는 벤치마크이며 구성 종목으로 속여 넣지 않는다. 현행 구성과 과거 구성은 다르다.
- 실제 구성 목록은 저장소에 제공되어 있지 않다. 허용된 source·날짜·historical membership을 확보해야 한다.
- `market_pipeline.py`의 기본 실행은 조회·검증만 한다. 적재 옵션도 일회용 CI PostgreSQL 대상만 허용한다.
- `session-schedule.yml.example`은 비활성 예제다. 운영용 Actions 스케줄로 활성화하지 않았다. 배포 cron이 있다고 추정하지 말 것.

### 8.2 2년 백필

- yfinance `auto_adjust=False`, `actions=True`, `repair=False`로 provider Close와 Adj Close를 별도 보존한다. Close가 거래 당시 원시 테이프 가격이라고 자동 간주하지 않는다.
- session source `yahoo_research`와 history source `yahoo_history_research`를 분리한다.
- 종목별 원자적 UPSERT, 요청 범위/manifest hash 기반 checkpoint, 부분 실패·재개·refresh를 지원한다.
- 범위가 달라지면 겹치는 기간도 다시 fetch한다. 네트워크까지 최소 증분 조회하는 구조는 아니다.
- 신규 상장·거래 정지 등으로 요청 기간의 세션이 누락되면 현재는 실패한다. 해당 예외를 무조건 보간해서 통과시키면 안 된다.
- production DB guard를 해제해 바로 적재하지 않는다. 운영 적재는 별도 설계·백업·검토가 필요하다.

### 8.3 Tiingo 연구 snapshot — #10

| 항목 | 구현/제약 |
|---|---|
| 인증 | 실행 환경의 `TIINGO_API_KEY`. URL/CLI 인자에 토큰을 넣지 않음 |
| 저장 | 새로운 로컬 디렉터리에 CSV·manifest·model_input. 기존 snapshot 덮어쓰기 금지 |
| 내용 | 원본/수정 OHLCV, 배당, 분할, source, session_close, actual available_at(취득시각), hash |
| 검증 | 요청 세션 완전성·중복·유한수·OHLC 관계·조정비율·기업행위 값. 결측 채움 없음 |
| 수집 시점 | NY 날짜 기준 당일 EOD는 수용하지 않는 보수적 gate. 이전 날짜까지만 |
| 모델 입력 | 앞에서부터 누적한 분할 보정 OHLC와 기준 주식 단위 거래량 |
| 중요한 의미 | **배당 재투자 포함 총수익률이 아님. 미래 실제 달러 종가도 아님.** |
| PIT 한계 | 현재 provider의 과거 수정본. 과거 당시의 공개 vintage를 복원한 것이 아님 |
| 실제 수행 | 키 미설정으로 live fetch 미실행, 독립 공급원 교차검증 미실행 |

주식분할이 나중에 발생해도 변환 과정 자체가 과거 입력을 다시 조정하지 않도록 했다. 그러나 upstream 원시 자료 정정·티커 매핑 오류까지 사라지는 것은 아니다. snapshot/hash는 수정 이력 추적 수단이며 정확성/권리 허가의 증명은 아니다.

모든 공급원 교체 전에 동일 기간·종목의 원시 가격, 분할·배당, 거래량 범위와 조정 방식을 비교한다. 상장폐지·합병·티커 변경·상장일·거래정지 예외와 과거 구성 종목을 포함해야 전체 NASDAQ에 대한 생존편향 없는 주장을 검토할 수 있다.

## 9. 예측 대상과 baseline

### 합의된 방향과 실제 구현 구분

| 항목 | 합의/후보 명세 | 구현 상태 |
|---|---|---|
| 해상도 | 확정 일봉 중심 | 수집·재현 코드 존재. live 취득 미완료 |
| 예측 타깃 | 분할 보정 가격 기반 미래 로그수익률, 배당 재투자 제외 | 기존 terminal replay와 새 log-return 평가 명세는 아직 완전히 통합되지 않음 |
| horizon | 5일은 기존 결과를 본 뒤 제안한 **사후 후보**. 주 horizon 미등록 | pilot에 근거해 선택 사유를 기록하고, 새 최종 평가 자료를 열기 전에 freeze 필요 |
| Naive | 예측 수익률 0 | 기존 가격 반복 baseline 구현 |
| Drift | 학습 구간 평균 로그수익률 | **기존 Phase 2 Drift는 평균 가격 변화량**이므로 새 명세와 다름 |
| Ridge | 사전 고정 lag/변동성/거래량, 학습 구간 내부 scaling·튜닝 | primitive와 대조군 테스트만 추가. 전체 runner 연결 미완료 |
| 후보 모델 | CSS ARIMA·LightGBM·foundation model | 비교 대상이며 세 기준선과 혼동하지 않음 |

CSS ARIMA는 statsmodels 정식 likelihood 구현이 아니라 SciPy 기반 conditional least-squares 근사다. DLinear도 공식 upstream 실행이 아니라 로컬 구조 구현이다. 명칭만 보고 동등한 모델로 비교하지 않는다.

공개 목표주가·매수/매도 신호·자동매매는 현 단계 완료 범위가 아니다. raw USD 가격, 분할 보정 가격, 총수익 지수의 목표를 섞으면 모델 성능 차이를 해석할 수 없다.

## 10. Walk-forward·검정력·횡단 상관

이 절이 예전 “공통 20일 경계+비중첩을 주 평가” 설명을 대체한다. **새 명세가 전체 평가기에 연결되었다는 뜻은 아니다.**

### 10.1 두 실험의 목적 분리

| 모드 | 학습 허용 규칙 | 추정 대상 |
|---|---|---|
| Operational | 예측 cutoff까지 실제로 타깃이 확보된 표본을 horizon별로 최대한 사용 | 최신 정보로 운용할 때의 성능 |
| Controlled history | 위 조건 + feature-row origin cutoff를 공통 최대 horizon만큼 제한 | 같은 학습 이력을 강제한 통제 비교 |

1일 모델에서 불필요하게 최근 19일을 버린 결과를 실운용 성능으로 부르지 않는다. 두 모드의 표·산출물·메타데이터는 분리한다.

각 표본은 feature origin, target end, actual availability를 가져야 한다. 예측 cutoff보다 target end 또는 availability가 늦으면 purge한다. 확정 데이터 취득 후의 예측이면 당일 종료 label이 알려질 수 있고, 취득 전이면 사용할 수 없다. 날짜만 보고 항상 `<` 또는 `<=`로 고정하는 대신 실제 이용 가능 시각을 표현해야 한다.

outer walk-forward와 내부 튜닝 모두 과거만 사용한다. 같은 fold에서 미래 학습 표본을 사용하지 않으므로 post-validation embargo의 적용 대상이 없다. 미래를 학습에 포함하는 다른 CV를 도입하면 별도 purge/embargo 명세가 필요하다. 과거 검증 표본도 이후 cutoff에서 label이 확보되면 사전 정의된 재학습에 들어갈 수 있다.

### 10.2 먼저 수행한 검정력 민감도 실험

실제 QS 검정력 추정은 아직 불가능하다. 아래는 가정한 MA(h-1) 오차 의존성에서의 계획 실험이다.

- 평가 날짜 756/1,260개, horizon 1/5/7/20, 가정 효과 0/3/5%.
- 날짜별 paired loss 차이의 SD를 baseline 평균 loss의 15%/30%로 가정했다. 주가 변동성이 아니다.
- 1,000회 Monte Carlo, 각 499회 circular block bootstrap, block=h/2h/4h.
- 종목 수는 독립 표본 수에 넣지 않았다. 날짜별 횡단 평균이 이미 집계 단위다.
- “5년”은 학습·warm-up 이후 평가용 날짜다. 원시 가격 5년만 있으면 평가 5년을 얻는다는 뜻이 아니다.

기존 horizon별 참고 검정력 표는 이 인계 문서에서 제거했다. SD를 baseline 평균 loss의 15%/30%로 가정한 데 실제 일별 pilot 근거가 없고, 두꺼운 꼬리·변동성 군집·regime 변화도 충분히 반영하지 못한다. 해당 표는 재현을 위한 연구 보고서 부록으로만 보관하며 **낙관적 가정 참고치**로 취급한다. 실제 시장 분포에서 보장되는 수학적 상한도 아니며 horizon 선정·모델 승격 근거로 사용하지 않는다.

현재 가장 유용한 결과는 검출력 숫자보다 **오탐률이 보정되지 않았다는 관찰**이다.

20일 horizon에서 block=20의 오탐률은 9.4%, block=80도 7.0%로 명목 5%보다 높았다. 큰 block이 자동 정답은 아니고, 작은 block의 높은 “검출력”을 좋은 성능으로 선택해서도 안 된다. **최종 block 길이와 주 추론 방식은 아직 승인하지 않았다.**

이 수치는 0보다 나은 평균 성능을 탐지하는 검정력이다. 기존 임시 운영 승격 조건인 “추정 개선 5% 이상이면서 CI 하한>0”의 통과 확률과 다르다. 모델/여러 baseline/여러 horizon 동시 비교의 다중성도 포함하지 않은 단일 contrast 계획 실험이다.

### 10.3 주 평가 방식 선정 조건

- 비중첩을 무조건 주 평가로 사용한다는 선언은 철회했다.
- 매일 origin을 두고 날짜 block 추론을 하는 방식이 후보이며, 비중첩 고정 phase는 민감도 점검용이다. 성능을 보고 좋은 phase를 골라서는 안 된다.
- 최종 holdout과 별도의 개발용 pilot에서 날짜별 paired loss SD·자기상관·regime 민감도를 추정해야 한다.
- 후보 block은 최소 h 이상이지만 h/2h/4h는 초기 점검 격자일 뿐이다. 시간 의존성 범위·장기분산·block 수·오탐률을 기준으로 선택 규칙을 개발 자료에서 고정한다.
- 어느 길이도 보정되지 않으면 “유의하지 않음/정보 부족”으로 보고한다. 일수를 늘려도 독립 정보가 그만큼 늘어난다고 가정하지 않는다.
- 검정력이 낮은 비유의 결과를 baseline과 동등함의 증거로 해석하지 않는다. 현재 주 horizon·block 길이·최종 holdout은 미확정이다. `validation/research_choices.json`에 primary_horizon/holdout/frozen_commit을 null로 기록했다.

### 10.4 횡단 상관·baseline·공급원 비교

**사후 선택/평가 오염 기록:** 2015~2017 AAPL과 2018~2025 Phase 2/리스크 결과를 이미 열람했다. 이 자료를 새 명세의 untouched 최종 holdout으로 재사용하지 않는다. 5일 선택은 기존 결과와 가정 기반 계산 이후에 제안됐으므로 과거로 소급해 사전 지정이라고 부를 수 없다. 새 평가를 열기 전에 선정 이유·주 contrast·기간·데이터 hash·freeze commit을 기록해야 한다.


1. dollar MAE를 여러 종목에서 그대로 평균하지 않고, 같은 정의의 로그수익률 절대오차를 사용한다.
2. 당시 구성 종목과 사전 지정 가중치(기본: eligible 종목 동일가중)를 고정한다. 관측 누락으로 유리한 종목만 남기는 조용한 교집합 처리는 금지한다.
3. 각 날짜의 baseline/candidate 평균 loss를 먼저 계산한다. 모든 모델·baseline·공급원 조건을 같은 날짜 블록으로 함께 재표집한다. ticker를 독립 표본처럼 bootstrap하지 않는다.
4. 공급원 교체는 기업행위 정의부터 맞추고 동일 종목·기간·origin·모델 설정·검증된 공통 평가 reference를 고정한다. 각 provider를 자기 자신의 정답으로 쓰면 공급원 효과와 정답 변경이 섞인다.
5. 모델-vs-baseline과 공급원-vs-공급원의 contrast는 별도 표로 보관한다. 검정 구간만으로 차이의 원인을 인과적으로 증명하지 말고 행 단위 discrepancy audit을 함께 남긴다.
6. 여러 기준선·모델·horizon의 검정은 joint date-block 동시 추론 또는 보정된 p-value의 다중성 처리 규칙을 사전 명세한다. 현재 미통합이다.

### 10.5 누수 테스트의 양쪽 대조군

`validation/test_design.py`는 operational/controlled 두 모드에서 모두 다음을 검사한다.

- **음성 대조:** 제외된 타깃과 미래 특징을 크게 바꿔도 동일 Ridge 예측은 불변.
- **양성 대조:** 포함된 타깃을 바꾸면 같은 비퇴화 Ridge fit의 예측이 실제로 달라짐.
- label availability 지연 시 학습 경계가 달라짐.
- ticker 하나를 100번 복제해도 평가 날짜 수가 늘지 않음.
- 결측 eligible 종목을 조용히 제외하지 않음.
- baseline/candidate pair가 동일 날짜 block으로 재표집됨.

이는 새 primitive의 검증이다. 전체 실제 공급원·내부 튜닝·운영 cutoff까지 포함한 end-to-end 누수 검증 완료와는 다르다.

## 11. 기존 실험의 해석

| 실험 | 데이터·평가 | 현재 해석 |
|---|---|---|
| 초기/Phase 4 PATH | 추적된 AAPL 2015-02-17~2017-02-16, 506개 관측, 20개 origin, 7일 경로 평균오차 | 오래된 단일 자산. 새 holdout 아님 |
| Phase 2 | 보고서상 SPY·QQQ·IWM·AAPL, 2018~2025, 자산별 2,011개 세션, 44개 origin, terminal 1/5/7/20 | 결과/manifest는 존재. 원본 extracted CSV는 이번 checkout에 없음 |
| Risk Phase 3 | 같은 4개 자산의 5/20일 미래 변동성·낙폭 | 가격 종가 예측과 다른 문제. 데이터 복원 필요 |
| #10 terminal replay | 기존 AAPL CSV 재사용, horizon별 10개 origin | 코드 재현·호환성 검사. 신규 실데이터 검증 아님 |
| #10 power | 합성 날짜별 오차 과정 | 계획 민감도/오탐 점검. 실제 QS 검정력 아님 |

### 기존 표본 구조의 제약

Phase 2의 4자산×44 origin은 독립 표본 176개가 아니다. 동일 44개 날짜를 공유하고 SPY·QQQ·IWM 세 ETF는 공통 시장 요인에 노출된다. 새 panel QQQ·AAPL·MSFT·NVDA도 생존한 대형 성장주/승자에 집중되어 있다. baseline을 이겨도 NASDAQ-100·상장폐지 종목·다른 regime으로 일반화할 근거가 약하다. 충분한 검정력 없이 못 이겼다는 결과를 일반적인 모델 무효나 동등성으로 단정할 수도 없다.

리뷰 중 제시된 ARIMA -3.09/+2.40/+1.63/+3.52%는 Phase 2가 아니라 #10의 10-origin legacy terminal replay 수치다. 구분은 필요하지만 **둘 다 이미 열람한 결과**라는 점은 같다.

`validation/legacy_loss_diagnostics.json`에 기존 저장 예측을 날짜별로 평균한 로그손실 차이의 SD와 ACF를 추가했다. 입력은 이미 본 Phase 2 ledger이며 실제 원시 시세를 새로 취득한 것이 아니다. ACF 한 lag는 **40거래일**이고 44개 공유 origin뿐이므로, 요청한 일별 overlapping pilot의 SD/자기상관 추정이나 검정력 표 대체 자료가 아니다. 실제 일별 pilot은 여전히 미확보다.

### 기존 CPU 후보 결과

PATH 비교에서 Naive MAE 약 1.9944, Simons-25M 약 1.9351로 평균 개선은 2.976%였다. 20개 window 중 win rate 65%, block 길이 3인 기존 결과 분석의 95% 구간은 약 [0.67%, 4.78%]다. 이 block 길이 3은 **7일 경로를 비중첩 origin 단위로 집계한 기존 20개 window**에 대한 분석이다. 매일 origin을 쓰는 새 7일 평가에서 block=3일을 허용한다는 뜻이 아니다.

ARIMA·LightGBM·DLinear·Chronos-Bolt의 해당 PATH 평균 MAE는 Naive보다 나빴다. Simons도 기존 임시 5% 평균 개선 기준을 충족하지 않았고, pretrained 데이터 중복·기간 편향이 미해결이라 운영 모델로 선정하지 않았다.

새 terminal replay에서 CSS ARIMA 개선은 horizon별 약 -3.09%, +2.40%, +1.63%, +3.52%였다. 두 LightGBM 설정은 Naive보다 오차가 컸다. PATH와 terminal 결과를 같은 표에 섞거나 최종 검증 결과로 홍보하지 않는다.

현재 Phase 2/리스크 보고서의 “실측”은 **과거 문서에 기록된 결과**다. 이번 인계 작업에서 원본 cache 재취득·hash 재확인·전체 재학습을 다시 수행하지 않았다. raw cache는 `manifest.json`/`prepare_data.py`에서 참조하지만 공개 다운로드 가능성과 재사용 권한은 재확인해야 한다.

Foundation-model code/weight/data의 라이선스는 각각 다르다. 기존 보고서는 Simons 코드 Apache-2.0, 가중치 OpenMDW-1.1을 기록한다. 새 사용·공개 전 실제 배포할 버전의 원문을 다시 확인한다. 출처/가중치 hash가 있다고 학습 데이터 중복 문제가 해소되는 것은 아니다.

## 12. 로컬 실행과 재현

권장 Python은 기존 CI와 맞춘 3.12, Node는 CI의 20이다. 사용자는 Windows/Git Bash/Conda 경험이 있으며 Python 3.14·회사 정책·컴파일 의존성 문제가 있었다. 3.14에서 무리하게 맞추기보다 격리된 3.12 환경으로 재현한다. provider·모델 설치는 비용 결제와 별개다.

### 12.1 새 인수용 clone

```bash
git clone https://github.com/dktpxmdkalshvps/QuantScreen.git
cd QuantScreen
git rev-parse HEAD
git status --short
```

읽기 전용의 완전한 재현은 위 출력의 main 커밋(`a44e73e…` 등)을 detached checkout해도 된다. 수정할 때는 별도 feature 브랜치를 만든다. 배포용 두 저장소는 별도로 clone하고 각 main을 기준으로 작업한다. 2026-12-17 이전 문서에 있던 `feat/forecast-research-data`·`fix/verified-market-data` 브랜치는 병합 후 삭제되어 더 이상 fetch되지 않는다.

```bash
git clone https://github.com/dktpxmdkalshvps/QS_front.git
git clone https://github.com/dktpxmdkalshvps/QS_render.git
```

### 12.2 백엔드 로컬 구동 — 일회용 로컬 DB만

프로젝트 디렉터리에서 Python 3.12 가상환경을 만들고 활성화한다. POSIX는 `.venv/bin/activate`, Windows Git Bash는 `.venv/Scripts/activate`, PowerShell은 `.venv\Scripts\Activate.ps1`이다.

```bash
python -m venv .venv
python -m pip install -r backend/requirements.txt
cd backend
```

비밀값 없는 local 설정을 로컬 환경변수 또는 gitignore된 파일로 준비한다. 예: `APP_ENV=local`, `DATABASE_URL=sqlite:///./local.db`, `CORS_ORIGINS=http://localhost:3000`. 운영 URL을 사용하지 않는다.

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

SQLite는 간단한 로컬 확인용이며 PostgreSQL 16/18 통합 테스트를 대체하지 않는다. `scripts/seed.py`는 필요 시 로컬 샘플 실험에만 사용한다. 통합 `main`의 백엔드는 #9를 포함하므로 샘플 호환 API가 빠진 동작(검증 데이터 없으면 503, 비조회 요청 405)을 로컬에서도 그대로 재현한다.

### 12.3 프론트

프론트의 gitignore된 `.env.local`에 `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`을 둔다. base URL 끝에 `/api`를 붙이지 않는다.

```bash
cd frontend
npm ci
npm run dev
```

검증은 같은 디렉터리에서 `npx tsc --noEmit`, `npm run build`를 실행한다. Next.js `NEXT_PUBLIC_*`는 브라우저에 공개되므로 DB 비밀번호나 provider token을 넣지 않는다.

### 12.4 연구 의존성과 테스트 — 저장소 root

```bash
python -m pip install -r pipeline/requirements.txt -r experiments/forecast-benchmark/phase2/requirements.txt
python -m unittest discover -s pipeline -p 'test_*.py' -v
python -m unittest discover -s experiments/forecast-benchmark/phase4 -p test_validate_results.py -v
python -m unittest discover -s experiments/forecast-benchmark/phase2 -p 'test_*.py' -v
python -m unittest discover -s experiments/forecast-benchmark/validation -p 'test_*.py' -v
```

#10에서 19+4+8+7=38개 로컬 테스트가 통과했고 최신 CI도 성공했다. 해당 파일들은 12-17 병합으로 `main`에 있으므로 위 명령을 `main`에서 그대로 실행할 수 있다. root unittest 전체 탐색은 각 실험의 같은 이름 `benchmark.py` import 충돌 가능성이 있으므로 위처럼 분리된 프로세스로 실행한다.

#9/QS_render main의 public-data 테스트는 다음과 같다. 배포용 저장소에서는 `httpx==0.28.1`이 추가로 필요하다.

```bash
python -m pip install -r requirements.txt httpx==0.28.1
python -m unittest discover -s tests -p test_public_data.py -v
```

### 12.5 API 키 없이 가능한 연구 재현

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python pipeline/forecast_replay.py --legacy-aapl --output research_outputs/legacy-terminal.json
python experiments/forecast-benchmark/phase4/validate_results.py --output research_outputs/legacy-path-validation.json
OPENBLAS_NUM_THREADS=1 python experiments/forecast-benchmark/validation/power.py --output research_outputs/power-sensitivity.json
```

Power 기본 설정은 8개 시나리오×1,000회 Monte Carlo다. 네트워크 요청은 없고 CPU 시간이 필요하다. 20일 시나리오는 저장된 결과와 정확히 재현되었다. 개별 모델 wall/CPU 시간은 장비마다 달라진다. Windows PowerShell은 `OPENBLAS_NUM_THREADS=1` 대신 `$env:OPENBLAS_NUM_THREADS="1"`처럼 설정한다.

### 12.6 실제 Tiingo 연구 입력 — 키와 권한 확보 후

`TIINGO_API_KEY`를 실행 환경의 비공개 secret으로 설정하고, 비어 있는 새 출력 디렉터리를 지정한다. 아래는 이 문서 기준 과거 날짜의 예시이며 실행일에 맞는 완료 세션으로 바꾼다.

```bash
python pipeline/tiingo_research.py --symbol AAPL --start 2020-01-01 --end 2026-12-14 --personal-research --output research_snapshots/AAPL-v1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python pipeline/forecast_replay.py --snapshot research_snapshots/AAPL-v1 --output research_outputs/AAPL-v1.json
```

아직 무료 계정에서 해당 기간·종목·기업행위 필드가 실제 제공되는지 시험하지 않았다. 구독료를 결제하거나 여러 종목을 한꺼번에 취득하기 전에 작은 요청으로 접근·쿼터·품질을 확인한다. 다운로드한 데이터는 private로 유지하고 raw 자료를 공개 Git에 추가하지 않는다.

## 13. 환경변수·권한·접근 인계

| 이름/접근 | 사용처 | 전달해야 할 내용 |
|---|---|---|
| `DATABASE_URL` | 백엔드·Alembic·CI 수집 | 실제 값은 secret manager/플랫폼 초대 경로로. 대상 DB·읽기/쓰기 역할·환경 구분 |
| `APP_ENV` | 백엔드 | local/ci/production 구분. 이 값만으로 수집 DB guard를 우회할 수 없음 |
| `CORS_ORIGINS` | FastAPI | 승인된 프론트 origin 목록. 사용자 인증 대체 아님 |
| `NEXT_PUBLIC_API_BASE_URL` | 프론트 | backend origin만 지정 |
| `NEXT_PUBLIC_API_URL` | 프론트 legacy fallback | 우선 키와 충돌하지 않도록 정리 필요 |
| `QS_PUBLIC_PRICE_SOURCE` | 샘플 제거 API | 승인된 정확한 저장 source. 기본 비활성, 운영 값은 이번에 미조회 |
| `TIINGO_API_KEY` | #10 private 수집 | 현재 환경에 없음. 브라우저·문서·URL·커밋에 노출하지 않음 |
| `QS_RESTORE_URL` | PostgreSQL CI | 일회용 복원 DB. 운영 DB URL 사용 금지 |
| `WEB_CONCURRENCY`, `PORT`, `PYTHON_VERSION` | 배포 | 배포 설정과 실제 런타임 일치 여부 확인 |
| GitHub | 3개 저장소·Actions | 공동개발자 초대·역할·리뷰/merge 책임자 지정 |
| Vercel | QS_front 프로젝트 | 프로젝트 연결 repo·production branch·빌드 env·도메인·배포 로그 접근 |
| Render/실제 DB 제공자 | QS_render·DB | 서비스/DB 소유자, 계정 초대, 배포/로그·backup/restore 접근 |
| 데이터 제공자 | 연구/공개 feed | 계정 소유자·요금제·쿼터·보관/모델학습/외부표시 권한 |

현재 실제 공동개발자에게 계정·secret·리소스 권한을 부여한 것은 없다. 사용자가 아직 지정하지 않은 상대에게 문서를 보내거나 공유 권한을 열지 않았다. 이 문서에는 플랫폼 비밀번호를 옮기는 대신 계정 초대와 역할 분리를 인계 항목으로 남긴다.

## 14. 배포·동기화·롤백

### 배포 순서의 기준

1. 실제 배포 저장소의 별도 feature 브랜치에서 수정·검증하고 PR을 만든다.
2. 코드 리뷰와 대상 SHA의 CI를 확인한다. DB 변경이 있으면 사전 backup/restore 증거를 확보한다.
3. 병합 권한은 프로젝트 소유자와 합의한 담당자에게 둔다. 이 문서 작성은 병합·배포 승인이 아니다.
4. 플랫폼의 실제 배포 SHA/로그를 확인하고 public HTTP/API/UI를 점검한다. 자동배포 켜짐 여부를 추정하지 않는다.
5. 운영 상태와 통합 저장소의 차이를 명시적으로 반영한다.

### 현재 동기화 상태

운영 QS_render에는 샘플 제거가 먼저 반영됐지만, 수집 가격 테이블 마이그레이션은 통합 저장소 쪽에만 있다(#4 revert). 이 차이는 의도된 것이고 `scripts/sync_drift_allow.txt`에 사유와 함께 적혀 있다.

통합 main의 `scripts/sync_from_split_repos.sh`는 이제 `rsync --delete`를 쓰지 않는다. #12(2026-12-16 병합)에서 rsync 호출을 없애고 Python stdlib 기반 committed-snapshot planner(`scripts/sync_snapshot.py`)로 바꿨다. 기본 실행은 파일·디렉터리·manifest를 쓰지 않는 dry-run이다. `--apply --plan-hash`를 명시해도 삭제 후보가 하나라도 있으면 전체 적용을 거부한다. 출처 repo·clean 상태·feature branch·symlink·계획 변경을 검사하고 삭제 override는 제공하지 않는다. 적용 시에도 자동 commit/push/deploy는 하지 않는다. 여러 파일 복사는 트랜잭션이 아니므로 중단 시 부분 수정은 feature branch에서 diff로 복구한다.

`SYNC_MANIFEST.md`는 2026-12-17에 실제 소스 커밋(`QS_front 90f7711`, `QS_render ca65748`)과 검사 명령으로 갱신했다. 2026-12-17 로컬 실행에서 `check`는 드리프트 0건(허용 10건), `sync_snapshot.py --dry-run`은 계획 변경 0건이었다.

### 드리프트 자동 검사

`scripts/check_sync_drift.py`가 `backend/`·`frontend/`의 커밋된 스냅샷을 QS_render·QS_front와 비교한다. `.github/workflows/sync-drift.yml`이 이것을 PR(`backend/**`·`frontend/**`·스크립트 변경), `main` 푸시, 매일 06:00 KST, 수동 실행에 걸어 돌린다. 의도적 차이는 `scripts/sync_drift_allow.txt`에만 적고 이유를 필수로 받는다. 현재 허용 목록은 10건이다(가격 마이그레이션 2건 `extra`, 배포 레포에만 있는 테스트 3건, 통합된 data-integrity 워크플로·문서 4건 `missing`, `frontend/.env.example` 1건 `missing`). 마지막 항목은 모노레포가 실제 Render 주소를 문서화하고 QS_front는 죽은 예시 주소를 아직 가지고 있어서 생기는 차이다. **QS_front를 고치면 그 줄을 지운다.** `backend/.env.example`과 `backend/docs/READ_ONLY_ROLLOUT.md`는 QS_render에서 그대로 가져와 차이 자체를 없앴다.

### 롤백

- 앱 롤백은 해당 플랫폼에서 확인된 이전 정상 배포와 환경변수 버전을 기준으로 계획한다.
- DB downgrade를 앱 rollback과 함께 자동 실행하지 않는다. backward compatibility와 복원 대상을 먼저 검토한다.
- 이전 배포가 가짜 시세를 제공했다면, 화면을 채우기 위해 그것을 정상 fallback으로 복구하지 않는다. 검증 데이터 부재를 명시하는 상태를 유지한다.
- 실제 백업 파일·복원 절차·담당자가 확인되기 전 운영 데이터 삭제·교체·유료 리소스 전환을 하지 않는다.

## 15. 알려진 문제와 미확인 사항

| 우선순위 | 항목 | 현재 상태/필요 조치 |
|---|---|---|
| P0 최우선 | 공개 관리 쓰기 경로 | 런타임은 `POST /` 405 `PUBLIC_WRITES_DISABLED`(2026-12-17 실측). 다만 `/openapi.json`에 POST 4개가 무인증 선언으로 남아 있어 계약 수준의 인증·경로 분리는 미완 |
| P0 최우선 | 자동 시작 마이그레이션·운영 백업 | `backend/start.sh`에서 마이그레이션 실행 없음(#2·#12 병합 반영). 운영은 플랫폼 시작 명령·배포 SHA를 직접 조회하진 않음. 운영 backup/restore 증거는 여전히 없음 |
| P0 최우선 | 삭제 동기화 | rsync `--delete` 제거, 기본 dry-run, 삭제 후보 시 적용 거부(#12 병합). 2026-12-17 dry-run 변경 0건 확인 |
| P1 (운영 위험 해소 뒤) | 최신 시장 데이터 미연결 | 운영 API는 의도적으로 unavailable. 진짜 데이터가 나온다고 안내하면 안 됨 |
| P1 | 통합/배포 저장소 불일치 | 2026-12-17 드리프트 0건. 이후는 `Sync drift` 워크플로·일일 06:00 KST 검사가 감시 |
| P1 | 실제 연구 pilot 미확보 | API 키·권한·샘플 취득·공급원 비교·기업행위 검증 필요 |
| P1 | 새 평가기 미완료 | Naive/새 Drift/Ridge 통합, nested validation, cutoff 메타데이터·multiplicity 처리 |
| P1 | 검정력·block 보정 | 합성 sensitivity만 실행. 실제 날짜 loss pilot 기반 추정 필요 |
| P1 | 종목 registry와 수집 universe 정합 | 현재 KRX/NASDAQ 혼재 registry와 NASDAQ-100+QQQ 목표가 다름. 표준 ticker/market과 공급자 symbol mapping·신규 종목 등록 필요 |
| P1 | 상장폐지·역사 구성·티커 매핑 | 미완료. 현행 생존 종목으로 index-wide 주장을 하면 안 됨 |
| P1 | 별칭 도메인 404 | README·API 표기 정리 완료(2026-12-17, 실측 404). Vercel 도메인 재연결은 선택 사항 |
| P1 | 운영 배포 식별 | 플랫폼 배포 SHA, 연결 repo/branch, DB 제공자·버전·플랜 확인 |
| P2 | 빈 lockfile | `experiments/forecast-benchmark/requirements.lock.txt` 0바이트. 중복 디렉터리는 2026-12-17 정리 완료 |
| P2 | cache 부재 | Phase 2/리스크 전체 재현용 extracted CSV 복원·권리/해시 재확인 |
| P2 | dependency 재현성 | Python 직접 요구사항 일부 범위 지정. 완전한 플랫폼별 lock 미완성 |
| 보류 | 디자인 | 데이터·평가 체계 이후 진행 |
| 보류 | 공개 예측·유료화 | 기능 형태·대가성·상담/상호작용·관할에 따른 검토 미완료 |

공개 서비스에 예측·추천을 내보내는 문제와 데이터 라이선스는 별개다. “연구용” 표시나 면책 문구만으로 둘 다 해결되었다고 판단하지 않는다. 공식 법령/금융위 자료는 18절에 연결했으며 이 문서는 정식 법률 의견을 대신하지 않는다.

## 16. 다음 작업과 완료 기준

### 단계 0 — 운영·도구 위험 차단

- 공개 쓰기 차단을 운영에 실제 적용하고 denial/읽기 회귀를 확인한다. 2026-12-17 `POST /` 405와 GET 200을 확인했다. 남은 것은 무인증 POST가 OpenAPI 계약에 남은 부분의 정리다.
- 시작 명령 override에 auto-migration이 없는지 확인한다. 저장소의 `start.sh`에는 마이그레이션이 없다. 보안 패치 자체는 schema/seed 변경이 없지만 다른 배포와 migration은 운영 backup 증거 없이 묶지 않는다.
- 동기화는 기본 dry-run·삭제 금지 가드로 실행한다(#12 병합). `Sync drift` 검사가 0건인 상태를 기준선으로 쓴다.
- 완료 증거: 대상 commit의 CI·요청 차단 관찰·읽기 회귀·가드 기본 dry-run 동작이다. 플랫폼 배포 SHA와 backup/restore 증거는 아직 없다.

### 단계 A — 인수 준비와 기준선 동결

- 새 clone에서 SHA·CI·배포 주소·분기 상태 확인.
- 평가 목적, 타깃 가격/수익률 정의, dividend 처리, 기준선 3개, cutoff/availability 스키마를 문서로 확정.
- “5% 실제 개선 탐지”, “추정치 5% 이상”, “실익 있는 최소 효과”를 서로 다른 조건으로 명세.
- 완료 증거: 버전 관리된 실험 설정·target 정의·metric·학습 경계·모드별 출력 계약.

### 단계 B — 독립 개발용 pilot와 검정력/보정

- 데이터 접근이 마련되면 작은 검증 panel(QQQ·AAPL·MSFT·NVDA 후보)부터 취득하고 corporate action·거래량·보관 조건 비교.
- 해당 panel은 편의 표본임을 기록한다. NASDAQ-100 전체 대표성·생존편향 해결을 주장하지 않는다.
- 날짜별 paired loss 변동과 시간 의존성을 pilot에서 추정. 검정력과 null calibration을 다시 계산해 block 선택 규칙을 freeze.
- 최종 holdout은 pilot/파라미터 선택에 사용하지 않는다.
- 완료 증거: 데이터 hash·취득시각·discrepancy report·오탐률/검정력 민감도·고정된 추론 방식. 불충분하면 결론을 “정보 부족”으로 남김.

### 단계 C — 실제 runner와 세 baseline 연결

- Operational/controlled 별도 실행, 학습 구간 내부 전처리·튜닝, 동일 날짜/종목 패널 비교.
- 경계 안·밖 변경의 양쪽 대조군을 실제 target 생성·모델 훈련까지 확장.
- 완료 증거: fixture 테스트뿐 아니라 동결 pilot의 예측 ledger, 날짜별 paired loss, 동일 resampling 인덱스, 재현 command/환경.

### 단계 D — 공급원 변경 검증

- 같은 평가 구조·정답 reference에서 공급원만 바꾼 paired 비교. 가격행/기업행위의 차이 원인을 함께 추적.
- 완료 증거: 공급원 효과와 재학습/seed 변동·정답 변경을 분리한 보고서. 단순 MAE 순위로 교체하지 않음.

### 단계 E — 운영 데이터와 화면

- 기존 종목 보존·운영 백업 확인, 별도 운영 적재/스케줄/권한 설계, 실제 DB 테이블·provider source와 API 연결.
- API에 source/거래일/수집시각/상태를 표시하고 UI까지 일치 확인.
- 완료 증거: 알려진 실제 관측과 API/UI의 표본 비교, 실패/부분 적재/stale 데이터 동작, 배포 SHA와 회귀 테스트.
- 공개 예측/유료화는 데이터 표시 권한과 서비스 법률 검토 후 별도 결정. 디자인은 그 이후다.

## 17. 공동개발 절차

### 첫날 인수 체크

- [ ] 프로젝트 소유자와 역할·리뷰·merge·배포 책임자를 정한다.
- [ ] 세 저장소 접근을 확인하고 새 clone을 만든다.
- [ ] 열린 PR이 0건인지, 세 저장소 `main` SHA를 다시 조회한다.
- [ ] 의존성 설치 후 담당 브랜치의 테스트를 재현한다.
- [ ] 실제 데이터/원본 cache/모델 가중치/계정 접근의 보유 여부를 확인한다.
- [ ] 비밀값 없이 환경변수 이름과 제공 주체만 문서화한다.
- [ ] 운영 DB·플랫폼 변경 권한과 backup/restore 절차를 확인한다.
- [ ] 최신 타깃·평가 명세를 읽고 이전 실험을 새 결과와 혼합하지 않는다.

### 작업 분리 제안 — 담당자는 아직 미지정

| 작업 축 | 책임 산출물 |
|---|---|
| 평가/모델 | target·baseline·walk-forward·power·누수/대조군·보고서 |
| 데이터 | source adapter·corporate actions·PIT/구성 목록·snapshot·품질 ledger |
| 백엔드/DB | 검증된 적재·마이그레이션·backup·인증·API 상태 계약 |
| 프론트 | status/source/date 표시·오류/빈 상태·접근성·이후 디자인 |
| 운영 | Vercel/Render 배포 SHA·env·도메인·로그·권한 |

브랜치는 작업 목적별로 만들고 main 직접 수정은 피한다. PR에는 문제와 변경 후 동작, 재현 명령, 실제 실행/미실행 항목, 데이터/운영 영향, 남은 위험을 명시한다. CI 통과 후에도 소유자 승인 없이 merge·운영 DB 쓰기·계정 비용 변경을 진행하지 않는 현재 협업 원칙을 유지한다.

“합성 fixture로 성공”, “기존 cache를 재분석”, “외부 provider 실제 취득”, “운영 배포 확인”은 PR에서 별도 표기한다. 새 모델은 사전 지정 기준선과 기간·종목을 고정해 검증한 뒤 평가한다.

## 18. 근거·문서 유지관리

### 상태 근거

- GitHub REST: 세 저장소의 branches, pulls(all), Actions runs 및 최신 Verify jobs 조회.
- 운영 HTTP: 2절에 기재한 GET만 실행. 이번 문서 작업에서 운영 write·migration·seed·배포·계정 초대는 수행하지 않음.
- 연구 SHA 고정 소스: [통합 `main` tree](https://github.com/dktpxmdkalshvps/QuantScreen/tree/a44e73e746c697d106fa2b8f93a45c85f016b45a). 2026-12-17 이전 문서에 있던 PR head `05991c3…`는 병합·브랜치 삭제 후 저장소에서 조회되지 않는다.
- 새 평가 결과: [POWER_REPORT.md](https://github.com/dktpxmdkalshvps/QuantScreen/blob/a44e73e746c697d106fa2b8f93a45c85f016b45a/experiments/forecast-benchmark/validation/POWER_REPORT.md), 같은 폴더 `power_sensitivity.json`·`design.py`·테스트.
- 새 수집/재현의 제한: [연구 변경 README](https://github.com/dktpxmdkalshvps/QuantScreen/blob/a44e73e746c697d106fa2b8f93a45c85f016b45a/docs/changes/forecast-research/README.md).
- 운영 HTTP 재실측: 2026-12-17 18:20 KST `GET /health` 200, `POST /` 405 `PUBLIC_WRITES_DISABLED`, `/openapi.json` POST 4개 security 없음, `/stocks/AAPL`·`/analysis/*` 503.
- 동기화 검사: 2026-12-17 로컬 `check_sync_drift.py` 드리프트 0건(허용 10건), `sync_snapshot.py --dry-run` 변경 0건, `test_safe_sync.py` 7개·`test_sync_drift.py` 8개 통과.
- 기존 데이터 manifest: `experiments/forecast-benchmark/phase2/data/manifest.json`. manifest 존재와 실제 cache 존재를 구분한다.
- Tiingo 필드/취득 시각 공식 문서: https://www.tiingo.com/documentation/end-of-day . 현재 계획의 근거이며 실제 제공 품질 검증을 대신하지 않음.
- 공개 서비스 검토용 공식 자료: [자본시장법 제101조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1026828667), [금융위원회 안내](https://www.fsc.go.kr/no010101/82887). 관할·서비스 형태별 적용 검토는 미완료.

### 갱신 규칙

PR 병합, 공급원 실제 취득, 평가 명세 freeze, 운영 DB/배포 변경, secret 소유자 변경 때마다 이 문서를 갱신한다. 최소한 확인 시각, main/feature SHA, PR 상태, 대상 SHA의 CI, 실제 배포 SHA, 데이터/backup 증거, 미완료 항목을 바꾼다.

과거 실험 보고서를 새 기준에 맞는 것처럼 조용히 고쳐 쓰지 않는다. 원래 타깃·데이터·평가 조건을 보존하고 새 프로토콜과 비교 한계를 추가한다. 새 담당자는 이 문서를 읽은 것만으로 API 키·운영 DB·historical membership·model weights가 인계되었다고 간주하지 않는다.
