# Alpaca Render 연결 테스트

GitHub Actions에서 Alpaca IEX 일봉 3종목을 조회하고 Render 임시 테이블에 적재합니다. 운영 테이블은 수정하지 않으며 트랜잭션을 롤백합니다.

## 준비

Repository Settings → Secrets and variables → Actions에서 Repository secrets를 등록합니다.

- ALPACA_API_KEY
- ALPACA_SECRET_KEY
- RENDER_DATABASE_URL: quant-postgres의 External Database URL

기존에 채팅에 공유한 DB 비밀번호는 교체하고 백엔드 연결 설정도 함께 갱신하세요. URL이나 키를 코드에 넣지 마세요.

## 실행

워크플로가 기본 브랜치에 반영된 후 Actions → Alpaca Render Connection Test → Run workflow를 선택합니다. PR은 자동 병합하지 않습니다.

성공 로그에는 Alpaca 행 수, 임시 테이블 종목별 건수, 롤백 완료가 표시됩니다. 실패하면 Secrets, DB 외부 접속 허용 범위, TEMP 권한, Alpaca 데이터 권한을 확인하세요. Actions 실행 시간은 계정의 사용량에 포함될 수 있습니다.

이 검사는 운영 테이블 스키마 및 정기 수집 작업, NASDAQ-100 전체 목록을 검증하지 않습니다.
