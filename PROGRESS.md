# PROGRESS — TS-DEV-HOME-02 홈페이지 뉴스 피드

- **브랜치**: `dev/ts-oc-01-integration` / **기준**: `main` `2637f0b`
- **최종 갱신**: 2026-12-20 KST
- **인수**: 오픈코드 작업 인수, 기존 TS-OC-01/TS-OC-03 완료 결과 재사용 및 최종 검증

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
- `tests/test_featured_news.py`: 8개 케이스 통과(자동/수동 id/수동 제목/미변경 유지/미발견 시 기존 유지+오류/이전 피드 기사 보존 편입/대표 변경 시 이전 지정 해제/실패 시 마지막 성공 보존).
- 워크플로 YAML 파싱 검증: pipeline 8개 + news-feed `update-news.yml` 정상(`jobs` 키 확인). Git push 재시도 3회로 보강.
- 실제 스크립트 임시 폴더 실행: 인증홈 40건(`calendar`/`public`/`safety`/`school` 각 10), 케어홈 51건(8개 분류 + 고정 법령 5건), `status.json` 기록 확인. (일부 외부 소스 HTTP 429 경고는 기존 동작과 동일하게 수집 지속)
- **홈페이지 호환성 확인(읽기 전용)**: `totalschool-biz-v9/pages/site-app.js`는 `cert_news.json`, `totalcare-v15-2/pages/site-app.js`는 `care_news.json`의 `articles` 배열만 소비(id `cert-`/`care-`/`pin-law-` 접두사 제외 필터, 필수 필드 `id·category·title·published_at·source·source_url·summary·body·kind` 유지). 추가 키 `featured_article_id`·`featured`·기사 `featured`는 하위 호환(무시됨). `status.json`·`featured_news.json`은 신규 파일로 기존 소비 코드 영향 없음.

## TS-DEV-HOME-02 최종 검증 (2026-12-20)

### 검증 수행 항목
- **GitHub 저장소 클론 및 최신 커밋 확인**: 최신 커밋 `c5ccaa2` (뉴스 피드 자동 커밋 푸시 실패 감지 보강)
- **워크플로 YAML 문법 검증**: `update-news.yml` 정상
- **오프라인 테스트 검증**: `tests/test_featured_news.py` 9개 테스트 전체 통과

### 기존 완료 사항 재확인
- **홈페이지 뉴스 피드**: update-news.yml 추가, 인증·케어 맞춤형 수집·분류, 대표뉴스 별도 지정 규격, 상태 기록, 원자적 파일 쓰기 모두 완료
- **대표뉴스 CLI**: `set_featured_news.py` 추가 (candidates, set, show, clear 서브커맨드)
- **운영 홈페이지 호환성**: `totalschool-biz-v9/pages/site-app.js`, `totalcare-v15-2/pages/site-app.js` 읽기 전용 검증 완료

## 미완료 / 참고
- 운영 홈페이지(`totalschool-biz-v9`, `totalcare-v15-2`)는 수정·배포하지 않음. `main` 병합·운영 반영은 대표가 직접.
- 대표뉴스 수동 지정은 `featured_news.json`에 값 입력 후 다음 갱신 시 반영됨.
- `update-news.yml`은 `dev/ts-oc-01-integration`에만 있고 `main`에는 없어 GitHub Actions API `workflow_dispatch`가 404(워크플로는 기본 브랜치에 있어야 등록됨). `main` 병합 후 매일 07:50 KST 스케줄·수동 실행이 활성화됨 — 병합 전까지는 로컬/회사 PC 실행으로 갱신 가능.
