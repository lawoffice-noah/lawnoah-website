# LAW NOAH 언어별 30·60·90일 성과 검토

한국어 `ko`, 영어 `en`, 일본어 `ja`, 독일어 `de`, 중국어 간체 `zh-cn` 순서로 누적 성과를 비교합니다. 홈페이지에서 상담 내용을 읽지 않습니다. 검색·방문·버튼·접수·상담·수임은 서로 다른 집계입니다. 방문자와 개별 의뢰인을 연결하지 않습니다.

## 1. 자료 보관과 집계 기간

- **운영자료는 반드시 저장소·배포 폴더 밖, 접근권한을 제한한 내부 저장소에 둡니다.** 공개 주소, Git 기록, Actions 산출물에 성과표·실제 CSV·API 키를 올리지 않습니다. 개인 이름·이메일·사건번호·상담 내용·서류·식별자를 운영자료에 넣지 않습니다.
- 기준일은 실제 공개일로 정합니다. 하루 중간에 공개했다면 첫 온전한 하루를 기준으로 삼을 수도 있습니다. 아래 날짜는 사용 예시입니다. 기준일을 첫날로 세어 각각 30일, 60일, 90일째까지 누적합니다. 집계표는 누적치끼리 더하지 않습니다.
- Python 3.10 이상에서 별도 설치 없이 실행합니다. `--init`은 최초 한 번만 사용하며 기존 양식을 덮어쓰지 않습니다.

```sh
python scripts/intl_metrics.py ../private/lawnoah --launch 2027-01-01 --init
python scripts/intl_metrics.py ../private/lawnoah --launch 2027-01-01
```

표준 출력으로 검토용 Markdown 표가 나옵니다. `--as-of 2027-03-31`처럼 집계가 끝난 날짜를 지정할 수 있습니다. 기본값은 한국시간 전날입니다. `—`는 정보 부족 또는 계산 불가, 숫자 0은 확인된 0입니다. 집계가 끝나지 않은 기간은 따로 표시합니다.

## 2. 사무소가 확인할 수치

양식 `totals.csv`에 미리 채워진 기간·언어별 한 행에 누적 수치만 입력합니다. 쉼표 없는 원 단위 정수를 쓰고 미확인은 비워 둡니다.

| 열 | 입력 기준 |
| --- | --- |
| visitors | 기존 분석 환경에서 해당 언어 경로·기간에 대해 중복 제거한 방문자 수를 확인할 때만 입력합니다. 방문 횟수·페이지뷰·일별 방문자 합계를 쓰지 않습니다. |
| inquiries | 사무소에서 스팸·중복을 제외하고 확인한 실제 상담 문의 수입니다. 최초 이용한 페이지 언어로 귀속합니다. 유입 언어가 불명확한 전화 등은 추정하지 않습니다. |
| consultations, retained | 위 문의 중 기간 말까지 실제 상담한 건수와 그중 수임한 건수입니다. 각 문의는 단계별 한 번씩 집계합니다. |
| fees_krw | 해당 수임 건의 실제 수납 보수 합계입니다. 부가세와 대납 실비 등은 일관된 기준으로 제외합니다. |
| maintenance_krw, translation_krw, interpretation_krw | 유지비, 번역비, 통역비를 언어별로 나눕니다. 공통 비용 배분 기준을 먼저 정합니다. |

수임전환율은 수임 건수 ÷ 실제 상담 건수, 비용 대비 차액률은 (수납 보수 − 세 비용 합계) ÷ 세 비용 합계입니다. 인건비 등 다른 비용은 빠져 있어 영업이익률과 다릅니다. 표본이 적을 때는 비율과 원 건수를 함께 봅니다.

`areas.csv`에는 한 문의를 한 분야에만 배정한 후 누적 합계를 입력합니다. 예시 행은 `2027-01-30,ja,family,4`입니다. 문의 양식의 텍스트를 복사하지 않습니다. 분야 코드는 `family`, `inheritance`, `civil`, `real-estate`, `criminal`, `recovery`, `market-entry`, `contracts`, `corporate-disputes`, `ma`, `school`, `labor`, `administrative`, `rehabilitation`, `bankruptcy`, `other`입니다.

## 3. 기존 검색 및 방문 분석

1. Google Search Console 실적 보고서에서 같은 시작일과 각 검토 종료일을 선택합니다. 영문 화면 기준으로 페이지 URL을 정규식으로 필터링합니다. 일본어는 `^https://lawnoah\.com/ja/`, 독일어는 `^https://lawnoah\.com/de/`, 중국어는 `^https://lawnoah\.com/zh-cn/`, 영어는 `^https://lawnoah\.com/en/`입니다. 한국어는 정규식 불일치로 `^https://lawnoah\.com/(en|ja|de|zh-cn)/`를 제외합니다. 도메인 속성이라면 호스트 범위도 확인합니다.
2. 언어별·기간별 내보내기 결과 중 일자별 CSV만 `30/ja/Dates.csv`처럼 넣습니다. `Chart.csv`도 지원합니다. 열은 `Date,Clicks,Impressions`이며 추가 열은 무시합니다. 날짜는 YYYY-MM-DD, 숫자는 쉼표 없는 정수입니다. 하루라도 누락됐다면 노출·클릭은 미확인으로 표시합니다. GSC 최신 실적은 늦게 확정될 수 있습니다. 검색 보고서 날짜는 서비스 자체 기준이므로 한국시간 문의와 일대일로 대응시키지 않습니다.
3. 선택적으로 같은 범위의 `Countries.csv`에는 `Country,Clicks`를, `Queries.csv`에는 `Top queries,Clicks`를 둡니다. 국가명은 영문 주요 국가명 또는 2~3자리 대문자 국가 코드입니다. 검색어는 저장 전에 개인 정보가 없는 일반 검색어만 선별합니다. 보고서는 지정한 검색어와 국가 중 클릭 3회 이상인 상위 5개만 표시합니다. 추가할 일반 검색어는 스크립트의 `TERMS`에서 검토합니다. 표의 검색 국가는 검색 유입 기준입니다. 전체 방문 국가는 기존 Cloudflare 등에서 경로 필터가 지원되면 별도로 확인합니다. 검색어 표에는 생략된 행이 있어 검색량 전체와 일치하지 않습니다.
4. 필요하면 원래 사용하던 분석 환경에서 방문자 수만 별도로 집계합니다. 방문자 수를 확인할 수 없다면 공란을 유지합니다. 이 작업을 위해 방문자 식별자를 새로 만들지 않습니다.

[Search Console 필터](https://support.google.com/webmasters/answer/17011165?hl=ko) · [내보내기](https://support.google.com/webmasters/answer/12919797?hl=ko)

## 4. 선택 사항인 버튼·접수 집계

기본값은 **비활성**입니다. 사용하지 않아도 상담폼과 수기 검토는 작동합니다. 대표변호사가 처리 목적·보유기간·해외 처리·관련 고지 및 동의 필요 여부·서비스 비용을 검토하고 승인한 뒤에만 적용합니다.

1. Cloudflare Pages 운영 프로젝트의 Settings → Bindings에서 Analytics Engine에 변수명 `NOAH_METRICS`, 전용 데이터셋 `lawnoah_metrics`를 지정합니다. 운영 환경에서만 `NOAH_MEASURE_ENABLED=true`를 설정합니다. 기존 메일·보안 바인딩은 유지합니다. 공개 측정 주소의 과도한 호출을 제한하도록 기존 Cloudflare 정책을 검토하고 배포합니다.
2. 메일 전송 API가 정상 접수한 뒤 호출하는 `recordAccepted`는 언어와 `accepted`, 한국 날짜만 집계합니다. 수신함 도착·유효 문의·상담·수임을 의미하지 않습니다. 메일 오류나 스팸 방지용 숨김 항목으로 걸러진 요청은 이 이벤트에 포함하지 않습니다.
3. 클릭 집계는 별도입니다. 개인정보 고지와 필요한 동의 절차를 적용한 다음 `scripts/intl_site.py`의 `MEASURE` 스크립트 태그에 `data-enabled="true"`를 추가하고 기존 태그도 동일하게 갱신합니다. 정규화·검사·승인·배포 후 확인합니다. 기본 상태의 스크립트는 클릭 측정 요청을 보내지 않습니다. 끌 때는 서버 설정과 해당 태그를 모두 원복합니다.
4. 클릭 수집은 같은 언어의 상담 페이지로 가는 링크(`contact`)와 상담폼 제출 버튼(`submit`)만 대상으로 합니다. 짧은 중복 클릭, 추적 거부 신호, 미리보기 화면은 제외합니다. 유효성 검사 실패 전의 클릭도 포함될 수 있고 브라우저 환경이나 봇에 따라 과소·과대 집계될 수 있습니다. 클릭 API는 허용된 언어·행동만 처리하며 조회 기능은 없습니다. 별도 쿠키, 의뢰인 ID, 사건 분야, 입력값, URL, 리퍼러를 Analytics Engine에 전달하지 않습니다. 네트워크 자체에는 서비스 운영상 연결정보가 필요하며 Analytics Engine은 기록 시각을 부여합니다. 이 집계용 데이터와 메일·운영 로그를 개인 단위로 결합하지 않습니다.
5. 조회 권한이 있는 내부 환경에서 `python scripts/intl_metrics.py ../private/lawnoah --launch 2027-01-01 --sql 30`을 실행해 누적 조회용 SQL을 생성합니다. Cloudflare의 Analytics Engine SQL API로 조회한 결과만 `30/events.ndjson`에 저장합니다. 60일과 90일도 같은 방식입니다. 데이터 보관 기간이 3개월이므로 각 단계의 결과를 내부에서 따로 보관하고 90일째에는 초기 데이터의 보존 여부를 확인합니다. 일부 기간만 측정했다면 정상 집계처럼 입력하지 않습니다. 표본 가중치를 반영한 추정치이며 행이 없으면 미확인으로 유지합니다.

[Pages 바인딩](https://developers.cloudflare.com/pages/functions/bindings/) · [집계 방식](https://developers.cloudflare.com/analytics/analytics-engine/sampling/) · [내부 조회](https://developers.cloudflare.com/analytics/analytics-engine/sql-api/) · [보유기간](https://developers.cloudflare.com/analytics/analytics-engine/limits/)

## 5. 검토 항목

- 30일에는 검색 가능한 페이지와 실제 노출의 차이, 언어별 검색어, 클릭 후 폼 도달과 제출 오류를 점검합니다.
- 60일에는 분야별 유효 문의, 상담 예약·진행, 실제 수임과 통역 비용을 함께 살핍니다.
- 90일에는 누적 수납 보수와 운영비를 비교합니다. 수임까지 긴 시간이 필요한 기업 사건과 개인 송무는 구분하여 다음 콘텐츠 투자를 결정합니다.

자동화 테스트는 `python tests/test_intl_metrics.py -v`로 실행합니다. 클릭과 서버 함수 테스트에는 Node.js 20 이상이 필요합니다. 테스트는 임의 집계치와 가짜 바인딩을 쓰며 운영 메일이나 측정 이벤트를 보내지 않습니다.
