# 언론보도 내부 기록과 공개 절차

`scripts/media_registry.py`는 홈페이지를 만드는 컴퓨터에서만 실행한다. 네트워크 호출, 자동 로그인, 외부 번역 API, 메일 발송, 자동 공개를 하지 않는다. 언론사 원문을 직접 대조하고 대표변호사 승인을 받은 사람이 그 결과를 기록한다. 해시는 검토한 문안의 동일성 확인용이다. 승인자의 신원 인증, 존재 시점의 공적 증명 또는 상표 인지도 판단을 대신하지 않는다.

## 보관 장소

- Git 저장소, Cloudflare 배포 경로, 공유 드라이브의 공개 폴더, CI 작업 경로를 피한다. 대표변호사와 승인된 담당자만 접근할 수 있는 암호화된 내부 경로를 정하고 백업도 같은 수준으로 보호한다. POSIX에서 전용 폴더는 소유자만 접근하도록 0700으로 만든다. Windows에서는 소유자와 허용된 담당자의 ACL을 먼저 점검한다.
- 접수 원문, 의뢰인 식별정보, 비공개 기자 연락처, 기사 전문·사진·로고는 넣지 않는다. 증빙은 적법하게 확보하고 보관할 수 있는 범위에서 필요한 부분만 별도 파일로 보관한다. 검토 기록에는 근거의 간략한 설명과 상대경로, 파일의 SHA-256을 남긴다. 파일 사본은 자동으로 만들지 않는다.
- 외부에는 `.github/media.json`에 승인된 내용과 승인 일자, 검토 여부, 해시만 반영한다. GitHub 브랜치와 Cloudflare 미리보기도 공개다. 파일명 앞의 점은 비공개 장치가 아니다. `ledger.json`, 검토본과 집계 파일을 커밋하거나 CI에 첨부하지 않는다.
- 보존 근거와 기간을 자료별로 정하고 만료 여부를 점검한다. 분쟁이나 보존의무가 있으면 관련 자료만 분리한다. 원문이 삭제되면 게시 적정성과 보존 근거를 재검토한다. 앞선 이력의 해시를 다음 기록에 연결해 중간 변경을 검사한다. 파일 전체의 재작성이나 마지막 기록의 삭제까지 막을 수 없으므로 접근 권한, 버전 백업, 필요시 별도 시점 확인 절차를 적용한다.

## 1. 등록 후보와 원문 확인

저장소 루트에서 실행한다. `WORK`는 **아직 없는** 전용 폴더여야 한다. 집계 시작일은 실제 측정 기준일로 선택한다. 아래 날짜와 변수는 실행법 예시다.

```sh
WORK="$HOME/private-lawnoah/media"
python scripts/media_registry.py "$WORK" init --launch 2027-01-01
```

공개 가능한 객관적 사실을 확인해 `$WORK/entry.json`에 하나의 항목을 작성한다. 다음 필드 외에는 넣지 않는다.

| 필드 | 입력 |
|---|---|
| id, type | 변경하지 않을 영문 소문자·숫자·붙임표 ID와 interview, column, citation, mention, appearance 중 하나 |
| outlet, originalTitle, originalLanguage, author | 원 매체·실제 원제목·원문 언어·공개 작성자명. 작성자 미확인 시 null |
| published, registered, modified, checked | 실제 게재일, 최초 홈페이지 등록일, 홈페이지 최종 수정일, 원문 열람 확인일을 YYYY-MM-DD로 각각 기록. 배포 지연으로 등록 예정일이 바뀌면 날짜 수정 후 재검토 |
| url, insight | 원 매체의 공개 HTTPS 주소와 실제 관련 인사이트의 공통 슬러그 또는 null. 단순 유사성으로 인용을 인정하지 않음 |
| participation, placement | 실제 참여 방식(interview, author, cited, mentioned, guest, release)과 게재 성격(independent, paid, press-release, unknown)을 구분. 독립성은 확인된 경우만 선택 |
| translations | ko, en, ja, de, zh-cn 각각에 title과 summary. 번역 제목과 자체 요약문만 사용하고 기사 본문을 옮기지 않음 |

한국어 기사의 경우 originalLanguage는 ko이며 translations.ko.title에 원제목을 정확히 넣는다. 예를 들어 매체가 인사이트를 명시적으로 인용했다면 type은 citation, participation은 cited로 두고 insight에는 `/insights/` 다음의 슬러그만 넣는다. 다섯 언어 모두에 해당 글이 있어야 한다. 언론사와의 대가 관계가 미확인이면 placement는 unknown으로 둔다. 원문이나 인용 관계 자체가 불분명하면 보류한다.

한국어 사실관계부터 확인한 뒤 외국어 제목과 요약을 작성한다. 단순한 언급을 인터뷰로, 배포자료를 독립 보도로, 인용 사실을 추천으로 바꾸지 않는다. 원문 표기와 인용 근거를 읽을 수 없으면 공개 후보에서 보류한다.

```sh
python scripts/media_registry.py "$WORK" draft entry.json
```

검토자는 출처의 실제 문맥, 동명이인 여부, 참여 형태와 대가성, 인용 및 권리 범위, 다섯 언어 의미 일치와 광고 표현을 각각 확인한다. 검증되지 않은 항목은 true로 바꾸지 않는다. 다음은 `$WORK/proof.json` 양식이다. `ID`에 검토하는 항목의 고유 ID를 지정한다. 증빙 파일이 없으면 evidence 키를 뺀다.

```json
{
  "id": "항목 ID",
  "sha256": "draft가 표시한 해시",
  "reviewer": "검토자 또는 내부 역할",
  "brand": "실제 브랜드 표기",
  "basis": "원문에서 확인한 위치와 법률사무소 노아에 연결되는 객관적 근거",
  "checks": {
    "original": false, "identity": false, "role": false, "rights": false,
    "translations": false, "advertising": false
  },
  "evidence": "restricted-evidence.pdf"
}
```

```sh
python scripts/media_registry.py "$WORK" review proof.json
python scripts/media_preview.py "$WORK" "$ID"
```

검토본은 `$WORK/preview-해시앞12자리`에 생성된다. 운영 카탈로그는 변경하지 않으며 이 폴더는 업로드하지 않는다. 기존 언어별 화면과 동일한 생성·검사 과정을 거친 뒤 검토본에만 수집 방지 및 양식 전송 차단 설정을 적용한다. 네트워크에 공개하지 않으며 열람이 끝나면 보존 기준에 따라 정리한다.

출력에는 내부 증빙 정보가 포함된다. 대표변호사에게 원문 링크, 인용 근거, 다섯 언어 문안, 노출 위치와 변경점, 검토 해시를 비공개로 제시한다. 오탈자를 고칠 때도 draft부터 다시 진행한다. 승인 전에는 다음 단계를 실행하지 않는다.

## 2. 승인, 배포와 사후 기록

`ID`, `HASH`, `DATE`는 같은 검토본의 ID, SHA-256, 실제 공개 승인일이다. `approve`는 받은 승인의 기록이고, `export`는 공개 대상 카탈로그의 로컬 갱신이다. 공개 승인일은 원문 확인일과 최종 수정일보다 이를 수 없다. 두 명령 모두 GitHub에 자동 게시하지 않는다.

```sh
python scripts/media_registry.py "$WORK" approve "$ID" "$HASH" --by 김보경 --date "$DATE"
python scripts/media_registry.py "$WORK" export "$ID"
python scripts/seo_normalize.py --normalize
python scripts/intl_verify.py
python -m unittest discover -s tests
git diff --stat
```

변경 내용을 검토하고 승인 범위의 파일만 PR에 포함한다. 운영 배포와 SEO 검증, 5개 언어 실제 페이지, 원문 및 관련 인사이트 링크와 IndexNow 결과를 확인한 뒤 그 운영 커밋(40자리)과 실제 공개 확인일을 입력한다. 아래 명령은 담당자의 확인 기록이며 배포의 성공을 스스로 추정하지 않는다.

```sh
python scripts/media_registry.py "$WORK" live "$ID" --date "$LIVE_DATE" --commit "$COMMIT"
python scripts/media_registry.py "$WORK" history "$ID"
python scripts/media_registry.py "$WORK" check "$ID" --date "$CHECK_DATE" --status unchanged
```

`check`에는 최근 초안의 원문 주소가 사용된다. 변경·삭제·접근불가 시 각각 changed, missing, unavailable로 기록한다. 접속 실패만으로 삭제되었다고 기록하지 않는다. 점검으로 공개 데이터가 자동 변경되지 않는다. 점검 이후 수정·발행은 원문과 확인일을 갱신하고 draft부터 다시 진행한다. 보도별로 검토·출력·운영 확인을 순서대로 끝낸 다음 다른 이력을 입력한다.

비공개 전환 승인 시 아래 명령으로 현재 공개 항목의 해시와 승인일을 대조해 카탈로그에서 제거한다. 생성·검증·PR·운영 확인 과정은 동일하다. Git 이력과 외부 검색 캐시에서는 별도 조치가 필요할 수 있다.

```sh
python scripts/media_registry.py "$WORK" withdraw "$ID" "$HASH" --by 김보경 --date "$DATE"
```

작업 PC 장애로 중단되면 다른 실행이 없는지 확인하고 `ledger.json`, Git diff와 실제 사이트를 대조한 뒤 남은 `.lock`을 회수한다. 카탈로그와 내부 기록은 서로 다른 파일이므로 직전 해시와 현재 값부터 비교한다.

## 3. 언어별 성과

[기존 성과 검토](intl-metrics.md)와 같은 30·60·90일 누적 기준으로 `$WORK/metrics.csv`의 언어별 집계값을 채운다. 미확인은 공란, 실제로 집계된 0만 0으로 쓴다. `report` 출력과 해당 기간 CSV를 내부 경로에 버전별 보관하고 누적 기간끼리 합산하지 않는다. 이후 정기 측정은 새 집계 기간별 파일로 관리한다.

- impressions, clicks는 Search Console의 언어별 언론보도 URL 정확히 일치 필터 결과다. 한국어는 /media, 외국어는 각 언어 접두사를 더한다.
- office, attorney, brand가 붙은 노출·클릭은 각각 ‘법률사무소 노아’, ‘김보경 변호사’, ‘LAW NOAH’ 정확 일치 검색어를 해당 언어 경로 전체에서 조회한다. 비공개 검색어나 생략된 값은 추정하지 않는다.
- referrals는 기존 분석에서 실제 외부 기사 링크의 유입으로 확인할 수 있는 수만 사용한다. 매체 도메인만 알려졌다면 개별 기사로 귀속하지 않는다. inquiries, consultations, retained는 해당 유입으로 확인한 문의·상담·수임 건수다. 개인 식별자나 자유 검색어, 상담 본문은 처리하지 않는다.
- 보도 건수는 기간 말까지 운영 확인을 기록한 항목 중 실제 보도일 기준 고유 ID 수다. 나중에 철회되어도 실제 보도 이력은 남긴다. 독립 인용은 citation과 independent를 모두 충족한 항목이다. 전체 언론 보도의 누락 없는 조사 결과로 해석하지 않는다.

```sh
python scripts/media_registry.py "$WORK" report
```


## 4. 사이트 연결과 공개 전 검사

승인된 보도 한 건은 원문 언어와 관계없이 하나의 ID를 유지한다. 새 항목이나 정정은 5개 언어의 제목과 요약을 동시에 검토한다. 최신 3건은 실제 보도일 내림차순으로 홈페이지에 노출한다. 같은 날이면 ID 내림차순이다. 승인 항목이 없으면 목록, 메뉴, 홈 영역과 사이트맵 항목을 제거한다.

각 언어의 목록은 `CollectionPage`와 `ItemList`로 구성한다. 출처는 외부 매체를 가리키고 노아가 게시한 해설만 해당 언어 인사이트에 연결한다. 기존 5개 RSS는 인사이트 전문 피드로 유지한다. 외부 기사를 인사이트로 복제하지 않는다. 승인된 보도 한 건으로 별도 피드를 개설하지 않는다. 향후 별도 보도 구독 수요와 발행량이 충분해지면 자체 요약을 대상으로 별도 피드를 검토한다.

- 승인 전 검토와 이력은 저장소 밖에서 관리한다. 실제 승인과 무관하게 해시만 맞춘 자료를 공개하지 않는다.
- 단위시험, 생성물 재현 검사, 내부 링크 검사 후 브라우저가 설치된 검토 환경에서 `python tests/intl_browser.py --media-only`로 메뉴와 홈 이동, 다국어 전환을 점검한다. 승인 건이 없는 상태에서는 기본 브라우저 검사를 사용한다.
- 운영에서는 `python scripts/intl_verify.py --live`가 사이트맵, 5개 언어 메뉴·목록과 소스 링크, 홈, CSS, 기존 인사이트와 피드, robots 정책을 대조한다. 외부 기사의 본문과 귀속 표시는 검토자가 원문에서 확인한다.
- 기존 IndexNow 워크플로가 운영 SEO 검사 성공 후 실제 변경·삭제된 자사 URL만 통지한다. 요청 수락과 검색 색인, 검색 노출은 각각 따로 확인한다.
