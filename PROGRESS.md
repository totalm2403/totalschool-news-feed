# PROGRESS — TS-OC-01 홈페이지 뉴스 피드

- **브랜치**: `dev/ts-oc-01-integration` / **기준**: `main` `2637f0b`
- **최종 갱신**: 2026-12-20 KST

## 완료
- **갱신 중단 원인 확인**: 저장소 루트에 `update-news.yml.template`만 있고 `.github/workflows/`에 워크플로가 없어 스케줄이 실행되지 않았음(Actions 실행 이력 0건).
- `.github/workflows/update-news.yml` 추가(매일 07:50 KST + 수동 실행, `cert_news.json`·`care_news.json`·`status.json` 커밋). 루트 `update-news.yml.template`도 동일 내용으로 동기화.
- `scripts/build_homepage_news.py`:
  - 대표뉴스 별도 지정 규격 `featured_news.json` 지원(`apply_featured`)
  - 지정 없음/미발견 시 기존 대표뉴스 유지, 기존 대표도 없으면 최신 1건 자동 지정
  - 인증·케어 맞춤형 수집·분류 로직 기존 유지(회귀 확인)
  - 실행 상태 `status.json` 기록(성공/실패·마지막 성공 시각 보존·오류)
  - 원자적 파일 쓰기(임시 파일 후 교체)
- `featured_news.json` 기본 템플릿 추가(비워둠 → 기존/자동 유지)
- `README.md` 갱신, `tests/test_featured_news.py` 추가

## 테스트
- `tests/test_featured_news.py`: 6개 케이스 통과(자동/수동 id/수동 제목/미변경 유지/미발견 시 기존 유지+오류/이전 피드 기사 보존 편입).
- 실제 스크립트 임시 폴더 실행: 인증홈 40건(`calendar`/`public`/`safety`/`school` 각 10), 케어홈 51건(8개 분류), `status.json` 기록 확인. (일부 외부 소스 HTTP 429 경고는 기존 동작과 동일하게 수집 지속)

## 미완료 / 참고
- 운영 홈페이지(`totalschool-biz-v9`, `totalcare-v15-2`)는 수정·배포하지 않음. `main` 병합·운영 반영은 대표가 직접.
- 대표뉴스 수동 지정은 `featured_news.json`에 값 입력 후 다음 갱신(또는 workflow_dispatch) 시 반영됨.
