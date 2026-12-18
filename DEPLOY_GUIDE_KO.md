# Pink Font Studio 공개 배포 준비

## 현재 버전
- Flask + Gunicorn 기반 공개 웹 서비스 구성
- Render Blueprint 설정 파일(`render.yaml`) 포함
- 상태 확인 주소: `/healthz`
- 생성 API 요청 크기, 글자 수, 획 수, 좌표 범위 검증 추가
- 기본 보안 응답 헤더 추가

## Render 배포 순서
1. 이 폴더의 파일을 본인 GitHub 저장소에 업로드합니다.
2. Render 계정을 만들고 GitHub 저장소 연결을 승인합니다.
3. Render 대시보드에서 **New → Blueprint**를 선택하고 저장소를 연결합니다.
4. 저장소 루트의 `render.yaml` 설정을 확인하고 배포합니다.
5. 배포가 끝나면 발급된 `https://...onrender.com` 주소로 접속합니다.
6. `https://...onrender.com/healthz`에서 `{"status":"ok"}` 응답을 확인합니다.

## Render 설정값을 직접 입력하는 경우
- Runtime: Python 3
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
- Health Check Path: `/healthz`

## 현재 버전의 한계
- 로그인, 사용자별 프로젝트 저장, 결제, 유료 권한은 아직 구현하지 않았습니다.
- 사진 OCR 자동 인식 및 한글 전체 글자 조합도 아직 구현되지 않았습니다.
- 저장된 사용자 글자 데이터는 서버에 보관하지 않고, 요청 중 폰트 파일을 만들어 내려줍니다.
- 현재 폰트 생성은 사용자가 입력한 글자만 대상으로 합니다.

## 유료 기능을 추가하기 전 필요한 작업
1. 계정과 안전한 로그인/세션 처리
2. 데이터베이스와 사용자별 프로젝트 저장
3. 무료/유료 권한을 서버에서 검증하는 구독·권한 시스템
4. 결제 서비스 연동 및 결제 완료 웹훅 검증
5. 개인정보 처리방침, 이용약관, 환불/문의 안내
6. 악용 방지, 요청 속도 제한, 오류 모니터링, 백업

결제나 유료 구독을 실제로 시작하기 전에는 보호자와 함께 계정·계약·세금·결제 관련 조건을 확인하세요. 비밀키나 결제 API 키를 GitHub 저장소에 올리지 말고 호스팅 서비스의 Secret/Environment Variables에만 보관해야 합니다.

## 무료 호스팅 주의
Render 무료 웹 서비스는 일정 시간 요청이 없으면 잠들 수 있고, 다시 접속할 때 시작 지연이 생길 수 있습니다. 공개 테스트용으로 먼저 사용하고, 방문자가 늘면 안정적인 요금제와 데이터베이스를 검토하세요.
