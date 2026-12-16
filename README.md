# Kid Finder — 소프트웨어개발 3회차 제출용 소스

## 배포
- 사용자 서비스: https://kid-finder.naru.pub/
- Flask API: https://kid-finder-api.onrender.com/
- 운영 백엔드: `main` 브랜치 (배포 커밋 `ebe76d96fb78b924853d50f2b7b6067ff0a338e4`)
- 이 브랜치는 2026-12-16에 운영 백엔드와 Naru의 프런트엔드 원본을 함께 모은 제출용 스냅샷입니다. 운영 브랜치 및 사이트는 변경하지 않았습니다.

## 구성
- `app.py`: Flask API, Gemini 상담 및 이미지·목격 진술·전단지 텍스트 처리
- `safe182.py`, `amber.py`, `safety.py`: 경찰청 공개 실종 및 안전 정보
- `sgis.py`, `juso.py`: 행정경계 및 주소 조회
- `facilities.py`, `push_api.py`: 안전시설 및 관심지역 테스트 알림
- `frontend/`: Naru 배포 페이지, CSS, JavaScript, 아이콘 등 정적 소스 32개
- `.env.example`: 필요한 환경변수 이름만 제공
- `prepare_frontend.py`: 지도 브라우저 키를 배포용 복사본에만 설정하는 제출용 도우미

## 실행
1. Python 가상환경을 만들고 `pip install -r requirements.txt`를 실행합니다.
2. `.env.example`을 복사해 `.env`로 저장하고 실제 발급받은 값을 입력합니다. GEMINI_MODEL에는 사용 가능한 모델명을 설정합니다. 서버는 `gunicorn app:app`으로 실행합니다.
3. 운영 사이트의 CORS 허용 주소는 `https://kid-finder.naru.pub`입니다. 다른 환경에서 실행하려면 서버의 허용 origin과 frontend의 API 기본 주소를 해당 환경에 맞춰 수정해야 합니다.
4. `python prepare_frontend.py`로 생성한 `dist/`의 내용을 Naru 정적 사이트에 올립니다. Google Maps 브라우저 키는 웹사이트 도메인(HTTP referrer) 및 필요한 API로 제한해야 합니다. 브라우저에 전달되는 키는 사용자에게 보일 수 있으므로 서버의 비밀 키와 분리합니다.

실제 키는 포함하지 않았습니다. `.env`와 `dist/`는 커밋하지 않습니다. 배포된 Naru 페이지는 원래 사이트와 동일한 기능을 제공하는 소스이며, 제출용 복사본의 지도 키 세 곳만 플레이스홀더 처리했습니다. 신고·제보 화면은 공식 경찰청 신고·제보 안내로 연결하며 직접 경찰에 접수하는 기능으로 설명하지 않습니다. 알림은 테스트 발송 기능이며 실제 자동 실종 경보 발송이 아닙니다. 신규 안전시설 데이터의 실서비스 응답은 별도 테스트가 필요합니다.
