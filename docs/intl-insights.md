# LAW NOAH 인사이트 5개 언어 발행

기본 단위는 동일한 slug의 한국어·영어·일본어·독일어·중국어 간체 5편이다. 주제는 법률의 제정·개정과 판례 변경을 중심으로 선정한다. 운영 중인 한국어·영어 HTML을 원고로 계속 쓴다. 일본어·독일어·중국어는 원문과 같은 순서의 텍스트를 관리하고 원문의 표, 각주, 근거 주소를 재사용한다. 별도 사이트나 외부 자동번역 서비스는 사용하지 않는다.

## 원고 준비

1. 공개 저장소로 보내기 전 독립적인 로컬 작업 트리에서 작업한다. 미승인 자료와 검토본, 내부 승인 대화는 저장소 밖에 둔다. 문의 양식과 처리방침, 실제 상담 내용은 이 과정의 입력이 아니다.
2. 국가법령정보센터의 해당 시행본·부칙·적용례, 대법원 판결 원문, 기관 발표와 첨부자료를 확인한다. 제정·개정 전후, 적용 범위, 수치, 기한·기산점, 판례 변경 범위, 다수의견·보충의견, 중간안과 확정본을 구분한다. 링크 접근이 제한되면 미확인 범위와 사용한 대체 근거를 검토자료에 명시한다.
3. 한국어 초안 및 최종 검토본을 대표변호사에게 보여주고 법률 내용의 승인을 기록한다. 새 글은 기존 상세 형식으로 insights/<slug>.html을 만들고, 번역 후 en/insights/<slug>.html을 같은 형식으로 준비한다. 이미 승인된 기존 한·영판은 별도 변경 승인 없이 본문을 고치지 않는다. 대표변호사가 승인한 한국어 문장과 일치하는지 한 번 더 확인한다.
4. 기존 상세 HTML의 구조를 사용한다. 제목 h1, 요약 .ni-article-summary, 작성자 .ni-author-line, 분류 .ni-breadcrumb의 마지막 li, Article JSON-LD의 발행일과 수정일, .ni-body 내에 id가 있는 h2와 표·각주·출처·고지문을 둔다. 공통 slug와 4개 주제 분류를 유지한다. 본문으로 인식되지 않는 새 태그, 링크 구조를 추가할 때에는 추출기와 시험도 갱신한다. 새 슬러그는 목록과 주제 페이지에 자동 반영된다.
5. 언어별 브랜드·법령명은 locales/insight-glossary.json에서 확인한다. 법률사무소의 성격과 대한민국 법령이라는 점을 유지하고 외국법 자격, 상담 언어, 통역을 추정하지 않는다. 출처도 언어별로 옮기되 원문 URL과 판례 식별자를 보존한다.

## 비공개 검토

Python 3.12와 beautifulsoup4, lxml을 사용한다. 저장소 루트에서 실행한다. WORK는 저장소와 분리된 새 경로다.

    export WORK=../private-insight-edition
    python scripts/insight_release.py inventory
    python scripts/insight_release.py prepare --work "$WORK"

각 글의 ko.txt, en.txt와 basis.json은 읽기 전용 대조 기준이다. 번역자는 ja.txt, de.txt, zh-cn.txt에서 한 줄을 원문 한 단위에 맞춘다. 제목·요약을 포함한다. 빈 줄, 실행 가능한 HTML, 한국어 본문 잔존을 허용하지 않는다. 한국 사건번호 표기는 유지할 수 있다. 공개했던 문단은 순서와 해시를 대조해 재사용하고 requiresTranslation에 변경된 원문의 행 번호를 표시한다. 기존 영문판은 문단 수가 달라도 되므로 내용상 영향을 받은 부분을 별도 검토한다. 삭제·이동으로 문맥이 바뀐 인접 단락도 재검토한다.

- 문단 중간의 각주는 basis.json의 inlineCitations에서 위치와 개수를 확인한다. 각 문단의 첫 번째 각주부터 {{1}}, {{2}} 순으로 해당 문장 옆에 기재한다. 숫자는 각주가 가리키는 자료 번호와 별개다. 요약에 남은 [1] 등 자료 번호는 그대로 둔다.

    python scripts/insight_release.py review --work "$WORK"

- comparison.json은 원문과 비교한 날짜·조문·금액·비율·사건번호 및 출처 대조 후보를 담는다. 숫자의 문자 표기, 통화 단위의 생략, 범위식, 표를 산문으로 합친 경우는 사람이 문맥을 판별한다. 이 검사 하나로 법적 의미가 같다고 결론내리지 않는다.
- review.html은 다섯 언어 본문을 나란히 펼쳐 볼 수 있는 오프라인 대조본이다. preview-* 디렉터리는 크롤링과 폼 제출을 억제한 로컬 검토용이다. 공개 저장소 또는 Cloudflare에 올리지 않는다.
- request.json에는 글별 다섯 해시, 변경 글, 목록 순서와 용어 사전이 반영된 검토 묶음 식별값을 둔다. 같은 검토본을 다시 만들 때에는 기존의 동일한 preview-* 폴더를 별도 보관한다.
- 번역자와 다른 검토자가 원문과 번역을 대조한다. 모호하거나 불일치한 부분은 교정 후 재검토한다. 미해결 판단과 기존 승인 문안 변경 후보는 대표변호사에게 수정 전후로 제시한다. 단순 조회 성공이나 자동 시험을 공개 승인으로 처리하지 않는다.

## 승인과 변경 이력

검토 대상 전체에 대해 대표변호사의 실제 공개 승인을 받은 후에만 내부 기록에서 발행 결정을 작성한다. 공개용 기록에는 성명·일자·해시·비식별 검토 요지만 둔다. 서명값은 콘텐츠의 동일성을 확인하는 해시다. 신원 인증이나 독립된 전자서명 역할은 하지 않는다.

- 외부 결정 JSON의 최상위 필드는 phase(publication), approvedBy(김보경), approvedOn, sha256(request.json의 묶음 해시), articles다. articles의 키는 request.changed의 키와 정확히 같아야 한다.
- 각 항목에는 sourceApproval, review, reason을 둔다. sourceApproval의 phase는 korean이고, approvedBy, approvedOn과 해당 한국어 sha256을 기록한다. 최초 이관에서만 이미 공개된 한국어판의 preapproved-korean, sourceCommit, publishedOn, sha256을 근거로 쓸 수 있다. 기승인 날짜를 추정하지 않는다. 새 원문은 새 승인을 받아야 한다.
- review에는 reviewer, reviewedOn, sha256(해당 changed 값), comparison(해당 comparison.articles[slug]의 intl_insights.digest), resolution과 checks를 기록한다. checks는 officialSources, legalMeaning, datesAndNumbers, scopeAndExceptions, terminology, noOmissionsOrAdditions의 독립 검토 결과다. 검토가 끝난 항목만 true로 표시한다.
- reason에는 게시·정정 사유를 기재한다. 한국 시각 기준으로 예정일과 실제 발행일이 달라지면 새 발행일로 검토본을 갱신한다. 날짜만 달라진 경우 본문이 그대로인지는 기존 번역과 다시 대조한다. 승인되지 않은 내용을 함께 발행하지 않는다.

    python scripts/insight_release.py release --work "$WORK" --decision ../approved-publication.json
    python scripts/insight_release.py verify
    python scripts/seo_normalize.py --normalize
    python scripts/intl_verify.py
    python -m unittest discover -s tests
    node tests/intl_contact.mjs

카탈로그와 언어별 원고·승인 확인서는 .github/insights/에 생성된다. 발행 후 원문 정정 시 새 작업 경로에서 다시 준비한다. 원문 변경, 영문판 변경, 한 언어의 수정만으로도 기존 묶음 검증은 실패한다. 수정 전 해시는 history와 Git에서 확인한다. 날짜와 변경 사유를 보존하며 번역이 같은 문단은 재사용한다. 새 번역문의 최초 발행일을 한국어판의 과거 발행일로 소급하지 않는다.

## 공개와 확인

- Playwright와 Chromium으로 tests/insight_browser.py, tests/intl_browser.py, tests/intl_form_e2e.py를 실행한다. 상담 시험은 합성 데이터와 가짜 외부 응답을 사용한다.
- 실제 승인 후에만 변경된 소스와 생성물을 하나의 PR에 반영한다. CI에서 생성물을 다시 만들어 누락을 검사한다. 공개 PR에 대한 Cloudflare 미리보기도 외부 공개다.
- PR 검사와 기존 승인 절차를 거쳐 main에 병합한다. SEO 동기화와 Production SEO Gate의 성공 여부, Cloudflare가 서비스 중인 URL과 새 콘텐츠, 5개 RSS와 sitemap, robots 정책을 확인한다. IndexNow는 해당 배포 검증 성공 후 실제 변경 URL을 다시 검사하여 통지한다.
- 개별 원고의 검색 노출과 색인 여부는 이후 Search Console 등에서 별도로 확인한다. 차단 정책 변경, 색인 보장, 실제 상담 메일 전송은 이 과정에 포함되지 않는다.


각주를 포함한 이전 발행본의 소스 해시는 최초 배포의 scripts/insight_migration.json과 공개 커밋으로 검증한다. 이후 신규 글에는 이관 처리를 사용할 수 없다. IndexNow는 직전 성공 기준 이후 변경분을 집계한다. 수동 재시도 시 검증된 main의 직전 기준 커밋을 before_sha에 입력한다.
