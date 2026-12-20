# 토탈스쿨 · 토탈케어 홈페이지 뉴스 자동 피드

- 매일 오전 07:50(한국시간) 클라우드에서 자동 실행되어 두 홈페이지의 최신 뉴스를 갱신합니다.
- **인증홈(`totalschool.biz`) 피드:** `cert_news.json` (안전인증 · 행정·예산 · 학교안전 · 시설·공사)
- **케어홈(`totalschool.co.kr`) 피드:** `care_news.json` (학교·교육시설 · 공공시설 · 경로당·복지시설 · 군부대 · 냉난방기 · 공기질·위생 · 계절점검 · 법령·기준)
- 본 저장소에는 공개 언론·공식 기관 보도 요약 및 출처 링크만 저장되며 내부 기밀·개인정보는 포함되지 않습니다.

## 자동 갱신 (TS-OC-01)

- 워크플로: `.github/workflows/update-news.yml` — 매일 07:50 KST 스케줄 + 수동 실행(`workflow_dispatch`)
- 실행 스크립트: `python scripts/build_homepage_news.py .`
- 갱신 결과: `cert_news.json`, `care_news.json`, `status.json`
  - `status.json`: `status`(`success`|`failed`), `last_attempt_at`, `last_success_at`, `last_error`, `feeds.{cert,care}` 요약
- 기존 피드 키(`site`, `updated_at`, `version`, `total`, `counts`, `articles`)는 그대로 유지됩니다.

## 대표뉴스 지정 규격 (`featured_news.json`)

`featured_news.json`의 `cert` 또는 `care`에 `article_id`(권장) 또는 `title`을 입력합니다. 지정 시각·지정자는 `designated_at`, `designated_by`에 기록합니다.

```json
{
  "cert": { "article_id": "cert-safety-xxxxxxxx", "title": "", "designated_at": "2026-12-20T09:00:00+09:00", "designated_by": "대표" },
  "care": { "article_id": "", "title": "", "designated_at": "", "designated_by": "" }
}
```

- **비워두거나 변경하지 않으면 기존 대표뉴스를 그대로 유지**합니다.
- 기존 대표뉴스도 없으면 최신 1건을 자동으로 대표 지정합니다.
- 지정한 기사를 현재·이전 피드에서 찾지 못하면 기존 대표뉴스를 유지하고 `featured.designation_error`에 사유를 남깁니다.
- 출력 피드에는 `featured_article_id`, `featured`(`article_id`, `title`, `category`, `source`=`manual`|`preserved`|`auto`, `designation_error`)가 추가되며 해당 기사에 `featured: true`가 표시됩니다.
- 운영 홈페이지(`totalschool-biz-v9`, `totalcare-v15-2`) 코드는 수정하지 않으며, `main` 브랜치 병합·운영 반영은 대표가 직접 진행합니다.

### 대표뉴스 지정 도우미 (`scripts/set_featured_news.py`)

```bash
python scripts/set_featured_news.py show                                  # 현재 지정 + 피드 반영 상태
python scripts/set_featured_news.py candidates --site cert                # 지정 가능 기사 목록(article_id 확인)
python scripts/set_featured_news.py set --site cert --id cert-safety-xxxx --by 대표
python scripts/set_featured_news.py set --site care --title "기사 제목 일부/전체" --by 대표
python scripts/set_featured_news.py clear --site cert                     # 지정 해제(다음 갱신 때 직전 대표 유지)
```

- 현재 피드에 존재하는 기사만 지정할 수 있으며, 쓰기는 원자적이고 다른 사이트(cert/care) 지정은 보존합니다.
- 지정 후 다음 뉴스 갱신(또는 수동 실행) 시 `manual` 대표뉴스로 반영됩니다.

## 테스트

```bash
python -m unittest discover -s tests -p "test_featured_news.py" -v
```
