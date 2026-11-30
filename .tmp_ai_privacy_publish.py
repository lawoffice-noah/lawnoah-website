from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SLUG = "2027-ai-personal-data-special-case"
DATE = "2026-11-30"

SOURCES = [
    "https://www.law.go.kr/lsRvsDocListP.do?lsId=011357",
    "https://moleg.kr/lawinfo/makingInfo.mo?lawSeq=89596&lawType=TYPE5&mid=a10104010000",
    "https://pipc.go.kr/np/cop/bbs/selectBoardArticle.do?bbsId=BS074&mCode=C010010000&nttId=12663",
    "https://www.law.go.kr/LSW/precInfoP.do?precSeq=184700",
    "https://pipc.go.kr/np/default/agenda.do?idxId=2021-0257&mCode=E030020000&op=view",
    "https://www.law.go.kr/LSW/precInfoP.do?precSeq=619455",
    "https://www.law.go.kr/precInfoP.do?precSeq=182863",
]

KO_TITLE = "AI 개발에 기존 고객 데이터, 쓸 수 있을까 — 2027년 개인정보보호법 AI 특례와 시행령안"
KO_DESC = "2027년 3월 9일 시행되는 개인정보보호법 AI 특례의 적용요건, 개인정보위 사전심의, 위험요인평가, 일부 조항 적용제외와 기업의 AI 데이터 거버넌스 준비사항을 정리합니다."
KO_SUMMARY = "기존에 적법하게 수집한 개인정보를 당초 목적과 다른 AI 개발에 이용하려면 익명·가명처리 곤란성, 강화된 안전조치, 법정 목적요건, 낮은 권리침해 위험과 개인정보위 사전심의를 충족해야 합니다."

EN_TITLE = "Can Existing Customer Data Be Reused for AI Development? — South Korea’s 2027 PIPA AI Special Regime"
EN_DESC = "South Korea’s 2027 PIPA AI special regime creates an approval-based path for reusing lawfully collected personal data in AI development, subject to necessity, safeguards, public-interest purposes, risk assessment and PIPC review."
EN_SUMMARY = "Reusing existing customer data for a different AI-development purpose will require more than an internal business decision: the controller must meet statutory conditions, obtain PIPC deliberation and resolution, and remain subject to disclosure, supervision and possible processing restrictions."


def cite(*nums: int) -> str:
    return "".join(f'<sup><a href="#source-{n}">[{n}]</a></sup>' for n in nums)


KO_SECTIONS = [
    (
        "01. 특례는 언제부터, 어떤 AI 개발에 적용되나",
        f'''<h3>1. 시행일은 2027년 3월 9일입니다</h3>
<p>법률 제21910호 「개인정보 보호법 일부개정법률」은 2026년 9월 8일 공포됐고, 공포 후 6개월이 지난 <strong>2027년 3월 9일부터 시행</strong>됩니다.{cite(1)}</p>
<h3>2. ‘인공지능기술’의 범위는 AI 기본법과 연결됩니다</h3>
<p>개정 개인정보 보호법은 ‘인공지능기술’을 독자적으로 새로 정의하지 않고, 「인공지능 발전과 신뢰 기반 조성 등에 관한 기본법」 제2조제3호에 따른 인공지능기술로 정의합니다.</p>
<p>따라서 개인정보보호법 특례의 적용대상은 AI 기본법상 인공지능기술 개념과 연결됩니다.{cite(1)}</p>
<h3>3. 신규개발뿐 아니라 성능개선도 포함됩니다</h3>
<p>법률은 AI 기술의 <strong>개발뿐 아니라 성능개선</strong>도 특례 범위에 포함합니다.</p>
<p>새 모델을 처음 구축하는 경우뿐 아니라 기존 모델의 추가학습·미세조정·성능향상도 특례 검토대상이 될 수 있습니다. 다만 이미 개발된 AI를 실제 고객평가·광고·채용·금융심사 등에 운영하는 모든 개인정보 처리가 이 조항 하나로 허용되는 것은 아닙니다.</p>''',
    ),
    (
        "02. 특례를 이용하기 위한 네 가지 핵심 요건",
        f'''<h3>1. 애초에 적법하게 수집한 개인정보여야 합니다</h3>
<p>제28조의12는 <strong>이 법 또는 다른 법령에 따라 적법하게 수집한 개인정보</strong>를 대상으로 합니다.</p>
<p>따라서 특례가 과거의 위법한 수집이나 불법적인 데이터 취득을 사후적으로 적법하게 만들어 주지는 않습니다. AI 개발기업은 데이터가 언제, 누구에게서, 어떤 법적 근거와 목적으로 수집됐는지를 먼저 확인해야 합니다.{cite(1)}</p>
<p>대법원도 불법적으로 유통되던 개인정보를 취득했더라도 이를 업무상 개인정보파일로 운용하기 위해 처리하면 개인정보처리자 책임이 사라지는 것은 아니라고 판단했습니다.{cite(6)}</p>
<p>과거 ‘이루다’ 사건에서도 개인정보위는 특정 서비스를 위해 수집한 카카오톡 대화정보를 이용자의 명시적 동의 없이 다른 AI 서비스의 개발·운영에 사용한 사업자에게 제재와 시정명령을 부과했습니다. 새 특례는 목적 외 이용에 대한 별도의 법적 경로를 만드는 것이지, 데이터 출처 확인을 생략하게 하는 제도가 아닙니다.{cite(5)}</p>
<h3>2. 익명·가명정보만으로는 AI 개발이 어려워야 합니다</h3>
<p>법률은 영상·음성·이미지·문자 등 정보의 특성과 AI 개발과의 관련성을 고려할 때 <strong>익명 또는 가명으로 처리해서는 AI 개발이 어려울 것</strong>을 요구합니다.{cite(1)}</p>
<p>따라서 원본 개인정보를 쓰는 것이 더 편리하다거나 모델성능이 다소 좋아진다는 사정만으로 이 요건을 충족한다고 단정하기 어렵습니다.</p>
<p>개인정보 보호법에는 이미 통계작성·과학적 연구·공익적 기록보존 등을 위한 가명정보 처리제도가 있습니다. 가명정보로 개발목적을 달성할 수 있다면 기존 제도를 먼저 검토해야 합니다. AI 특례는 가명처리를 피하기 위한 편의적 우회로가 아닙니다.</p>
<h3>3. 강화된 안전장치를 갖춰야 합니다</h3>
<p>법률은 기술적·관리적·물리적 조치가 마련된 환경에서 처리하거나, 클라우드 등 개별 처리환경에 맞는 추가 안전조치를 갖추도록 요구합니다.{cite(1)}</p>
<p>시행령 입법예고안은 기존 안전성 확보조치에 더해 다음 네 가지를 요구합니다.{cite(2,3)}</p>
<div class="ni-table-wrap" role="region" aria-label="강화된 안전조치" tabindex="0"><table><thead><tr><th>강화된 안전조치</th><th>주요 내용</th></tr></thead><tbody><tr><td>책임체계</td><td>특례 개인정보 책임자 지정, 내부관리계획 수립·시행</td></tr><tr><td>범위통제</td><td>개인정보위 심의·의결 범위 밖 이용 방지</td></tr><tr><td>접근통제</td><td>접근권한의 제한과 통제</td></tr><tr><td>종료관리</td><td>이용 필요성이 사라진 개인정보의 파기</td></tr></tbody></table></div><p class="ni-table-hint">표는 좌우로 스크롤하여 확인할 수 있습니다.</p>
<p>개별 사건의 개인정보 특성, 처리방법·환경, AI 결과물의 이용형태와 범위에 따라 개인정보위가 추가 안전조치를 심의조건으로 부과할 수도 있습니다.</p>
<p>결국 특례 데이터에는 데이터셋별 목적, 접근자, 처리환경, 로그, 보존기간과 파기시점을 연결하는 <strong>AI 전용 데이터 거버넌스</strong>가 필요합니다.</p>
<h3>4. 법이 정한 목적요건과 낮은 권리침해 위험을 충족해야 합니다</h3>
<p>AI 개발목적이 아래 어느 하나를 <strong>포함</strong>하면서, 정보주체 또는 제3자의 이익을 부당하게 침해할 우려가 현저히 낮아야 합니다.{cite(1)}</p>
<div class="ni-table-wrap" role="region" aria-label="법률상 목적요건" tabindex="0"><table><thead><tr><th>법률상 목적</th><th>내용</th></tr></thead><tbody><tr><td>공공의 이익</td><td>공공의 이익 증진</td></tr><tr><td>개인·제3자 보호 또는 사회적 이익</td><td>정보주체나 제3자의 이익 보호 또는 사회적 이익 증진</td></tr></tbody></table></div><p class="ni-table-hint">표는 좌우로 스크롤하여 확인할 수 있습니다.</p>
<p>법문이 개발목적이 이를 ‘포함’할 것을 요구하므로, 영리적·사업적 목적이 병존한다는 이유만으로 특례에서 곧바로 배제된다고 단정할 수는 없습니다.</p>
<p>다만 “AI 모델이 회사 매출을 증가시킨다”는 사적 사업목적만으로는 부족합니다. 법정 목적요건과 낮은 권리침해 위험을 함께 설명할 수 있어야 합니다.</p>''',
    ),
    (
        "03. 외부 AI 업체를 이용할 때는 ‘위탁’과 ‘제3자 제공’을 구별해야 합니다",
        f'''<h3>1. 특례의 직접적인 허용대상은 개인정보의 ‘목적 외 이용’입니다</h3>
<p>제28조의12는 개인정보처리자가 적법하게 수집한 개인정보를 당초 목적과 다르게 <strong>이용</strong>하는 것을 허용하는 조항입니다.</p>
<p>다른 회사에 개인정보를 넘겨 그 회사가 자신의 독립적인 사업목적으로 사용하도록 하는 제3자 제공까지 자동으로 허용한다고 이해해서는 안 됩니다.{cite(1)}</p>
<h3>2. 외부 개발사에 맡기는 진정한 처리위탁은 별도로 검토합니다</h3>
<p>대법원은 제3자 제공과 처리위탁을 개인정보 취득 목적과 방법, 대가, 실질적인 관리·감독, 누구에게 실질적인 이용 필요가 있는지 등을 종합해 구별합니다.{cite(4)}</p>
<p>외부 AI 개발사가 개인정보처리자의 지휘·감독 아래 승인된 모델개발 업무만 수행한다면 처리위탁 구조가 될 수 있습니다.</p>
<p>그러나 처리위탁이라도 제26조에 따른 문서화, 공개, 수탁자 교육·감독, 목적 외 이용 금지 등 의무는 별도로 검토해야 합니다. 제26조는 제28조의15의 적용제외 목록에 포함돼 있지 않습니다.</p>
<h3>3. 적법하게 제공받은 개인정보의 후속 이용은 해석상 쟁점이 남습니다</h3>
<p>제28조의15는 제19조, 즉 개인정보를 제공받은 자의 이용·제공 제한도 적용제외 가능 조항에 포함합니다.</p>
<p>이에 따라 다른 개인정보처리자로부터 적법하게 제공받은 개인정보의 후속 AI 개발 이용도 특례 대상이 될 수 있는지 해석상 논의가 생길 수 있습니다.</p>
<p>다만 개인정보위의 현재 설명은 당초 적법하게 수집한 개인정보의 처리자를 중심으로 하고 있고, 법률의 직접적인 허용문언도 목적 외 ‘이용’입니다. 구체적인 운영기준이 나오기 전에는 이를 제3자 간 데이터 이전을 폭넓게 허용한 규정으로 단정하지 않는 것이 안전합니다.{cite(3)}</p>''',
    ),
    (
        "04. 개인정보위 심의와 위험요인평가는 어떻게 진행되나",
        f'''<h3>1. 회사의 자체 판단만으로 특례가 성립하지 않습니다</h3>
<p>개인정보처리자는 법률상 요건을 갖췄는지에 대해 개인정보위의 <strong>사전 심의·의결</strong>을 받아야 합니다.</p>
<p>개인정보위는 정보주체의 권리보장과 안전한 처리를 위해 필요한 범위에서 조건을 붙일 수 있습니다.{cite(1)}</p>
<h3>2. 시행령안은 별도의 전문위원회를 둡니다</h3>
<p>시행령안은 AI와 개인정보 보호에 관한 전문성을 반영하기 위해 별도의 전문위원회를 두고 본위원회의 심의·의결 사항을 사전에 검토할 수 있도록 합니다.{cite(2,3)}</p>
<p>신청자료에는 모델 구조와 개발단계, 개인정보 항목과 데이터 흐름, 익명·가명처리로 개발이 어려운 이유, 보안환경, 결과물 사용범위와 정보주체 권익에 미치는 영향 등의 기술적 자료도 필요할 가능성이 큽니다.</p>
<h3>3. 고위험 사건에는 위험요인평가가 추가됩니다</h3>
<p>모든 특례 사건에 위험요인평가가 필요한 것은 아닙니다.</p>
<p>개인정보위는 민감정보·고유식별정보 처리 여부와 정보주체의 권리·이익에 미치는 영향 및 위험도를 고려해 대통령령상 기준에 해당하는 경우 심의 전에 위험요인평가를 실시하고 결과를 제출하도록 해야 합니다.{cite(1)}</p>
<div class="ni-table-wrap" role="region" aria-label="위험요인평가 대상" tabindex="0"><table><thead><tr><th>위험요인평가 대상</th><th>예시</th><th>주요 검토사항</th></tr></thead><tbody><tr><td>민감정보·고유식별정보 이용</td><td>건강·생체정보, 주민등록번호</td><td>실제 필요성, 필드 최소화, 유출·재식별 위험</td></tr><tr><td>특별보호 정보주체의 특성 반영</td><td>아동의 음성·영상·학습행태</td><td>취약성, 장기적 영향, 보호자·아동 권리</td></tr><tr><td>지속적 관찰·추적·평가·예측</td><td>행동분석, 성향예측, 프로파일링</td><td>감시 위험, 추론범위, 편향과 오판</td></tr><tr><td>권익에 중대한 영향을 미치는 판단·결정</td><td>채용·신용·보험·복지·교육·의료</td><td>차별·배제, 설명 가능성, 인간의 개입</td></tr></tbody></table></div><p class="ni-table-hint">표는 좌우로 스크롤하여 확인할 수 있습니다.</p>
<p>위 표는 2026년 11월 23일 입법예고안을 기준으로 하며 최종 시행령에서 문언이 달라질 수 있습니다.{cite(2,3)}</p>
<h3>4. 유사사례는 심의절차가 간소화될 수 있습니다</h3>
<p>종전 심의사례와 비교해 AI 개발목적, 개인정보의 종류·범위, 처리방법과 환경 등 주요 사실관계에 중대한 차이가 없고 기존 판단기준과 조건을 적용할 수 있다면 절차가 간소화될 수 있습니다.</p>
<p>새로운 위험이 발생하거나 기존 위험이 현저히 증가한 경우에는 간소화 대상에서 제외됩니다.{cite(2,3)}</p>
<p>현재 공식 입법예고 자료에서는 최초 사건 30일, 유사 사건 15일과 같은 <strong>법정 처리기간은 확인되지 않으므로</strong>, 이를 확정적인 신청 처리기간으로 전제해서는 안 됩니다.</p>''',
    ),
    (
        "05. 일부 개인정보보호법 조항은 적용하지 않을 수 있지만 자동면제는 아닙니다",
        f'''<p>제28조의15는 특례에 따라 개인정보를 이용하는 경우, <strong>승인범위 안에서 개인정보위의 별도 심의·의결을 거쳐</strong> 다음 조항을 적용하지 않을 수 있도록 합니다.{cite(1)}</p>
<div class="ni-table-wrap" role="region" aria-label="적용제외 가능 조항" tabindex="0"><table><thead><tr><th>조문</th><th>규율 내용</th><th>적용제외의 의미</th></tr></thead><tbody><tr><td>제18조</td><td>목적 외 이용·제3자 제공 제한</td><td>승인된 목적 외 이용에 대한 일반 제한 일부 완화</td></tr><tr><td>제19조</td><td>제공받은 자의 이용·제공 제한</td><td>승인범위 안의 후속 이용 제한 일부 완화 가능</td></tr><tr><td>제20조</td><td>개인정보 수집 출처 등의 통지</td><td>적용제외 여부를 별도 심의</td></tr><tr><td>제20조의2</td><td>개인정보 이용·제공 내역의 통지</td><td>적용제외 여부를 별도 심의</td></tr><tr><td>제23조</td><td>민감정보 처리 제한</td><td>승인범위 안에서 적용제외 가능</td></tr><tr><td>제24조</td><td>고유식별정보 처리 제한</td><td>승인범위 안에서 적용제외 가능</td></tr><tr><td>제24조의2</td><td>주민등록번호 처리 제한</td><td>승인범위 안에서 적용제외 가능</td></tr><tr><td>제25조</td><td>고정형 영상정보처리기기</td><td>승인범위 안에서 적용제외 가능</td></tr><tr><td>제25조의2</td><td>이동형 영상정보처리기기</td><td>승인범위 안에서 적용제외 가능</td></tr><tr><td>제28조의8</td><td>개인정보 국외이전</td><td><strong>국외 처리위탁인 경우에만</strong> 적용제외 가능</td></tr></tbody></table></div><p class="ni-table-hint">표는 좌우로 스크롤하여 확인할 수 있습니다.</p>
<h3>1. 국외 처리위탁만 대상이고, 국외 제3자 제공은 다릅니다</h3>
<p>해외 클라우드나 해외 AI 개발사에 개인정보 처리를 맡기는 <strong>국외 처리위탁</strong>은 개인정보위 심의를 통해 제28조의8을 적용하지 않을 여지가 있습니다.</p>
<p>반면 독립적인 국외 제3자의 사업목적으로 개인정보를 제공하는 국외이전은 적용제외 범위로 명시돼 있지 않습니다. 국외 처리위탁도 자동면제가 아니라 개인정보위가 적용제외 여부를 별도로 심의·의결해야 합니다.</p>
<h3>2. 정보주체 권리 조항은 원칙적으로 계속 적용된다고 읽힙니다</h3>
<p>제35조 이하의 열람, 정정·삭제, 처리정지 등 정보주체 권리 조항은 제28조의15의 적용제외 목록에 포함돼 있지 않습니다.</p>
<p>따라서 법문상 특례 처리 중에도 이러한 권리규정은 원칙적으로 계속 적용된다고 해석하는 것이 타당합니다. 다만 실제 권리행사의 범위와 대응방법은 향후 운영기준과 개별 처리구조를 함께 확인해야 합니다.</p>
<h3>3. 승인범위를 벗어나면 일반 규정이 다시 적용됩니다</h3>
<p>적용제외는 <strong>제28조의12에 따라 이용하는 범위</strong> 안에서만 가능합니다.</p>
<p>승인받은 데이터 항목, 모델, 개발목적, 처리환경이나 이용범위를 벗어난 처리는 특례의 보호를 받지 못할 수 있고, 목적 외 이용 등 일반 개인정보보호법 위반에 따른 제재 문제도 별도로 발생할 수 있습니다.</p>''',
    ),
    (
        "06. 승인 후에도 공개·감독·처리제한이 이어집니다",
        f'''<h3>1. 개인정보 처리방침에 반영해야 합니다</h3>
<p>특례 심의를 받아 개인정보를 이용하려는 개인정보처리자는 <strong>개인정보 이용목적과 유형을 개인정보 처리방침에 포함</strong>해야 합니다.{cite(1)}</p>
<h3>2. 심의결과도 공개됩니다</h3>
<p>개인정보위는 심의·의결 후 심의를 요청한 자와 주요 내용, 위험요인평가 결과의 요약을 인터넷 홈페이지 등에 공개해야 합니다.{cite(1)}</p>
<h3>3. 개인정보위가 주기적으로 이행상황을 감독합니다</h3>
<p>개인정보위는 심의·의결 사항의 이행 여부를 주기적으로 관리·감독하고, 필요한 범위에서 자료제출을 요구할 수 있습니다.{cite(1)}</p>
<h3>4. 다음 다섯 가지 사유가 생기면 처리가 전부 제한됩니다</h3>
<ol><li>거짓이나 부정한 방법으로 심의를 받은 경우</li><li>제28조의12의 특례요건을 충족하지 못하게 된 경우</li><li>개인정보위가 부과한 조건을 충족하지 못한 경우</li><li>특별한 사유 없이 <strong>개인정보위의 심의·의결을 받은 날부터 6개월 이내</strong>에 처리를 시작하지 않은 경우</li><li>중대한 사정변경으로 개발목적 달성이 명백히 불가능해진 경우</li></ol>
<p>개인정보위는 위 사유가 발생하면 개인정보 처리 <strong>전부를 제한해야 합니다.</strong>{cite(1)}</p>
<p>특히 6개월 착수기한은 실제 프로젝트 일정과 연결됩니다. 인프라·인력·계약·보안환경이 준비되지 않은 상태에서 너무 일찍 신청했다가 <strong>개인정보위의 심의·의결을 받은 날부터 6개월 이내</strong>에 처리를 시작하지 못하면 법문상 처리 전부가 제한될 수 있습니다.</p>
<p>따라서 특례 신청은 단순한 법률검토 완료일이 아니라 실제로 승인조건에 따라 개인정보 처리를 개시할 수 있는 시점을 기준으로 역산하는 것이 좋습니다.</p>''',
    ),
    (
        "07. 기업이 신청 전에 준비할 실무 점검표",
        f'''<div class="ni-table-wrap" role="region" aria-label="AI 개인정보 특례 실무 점검표" tabindex="0"><table><thead><tr><th>점검영역</th><th>핵심 질문</th></tr></thead><tbody><tr><td>AI 범위</td><td>AI 기본법상 인공지능기술 개발·성능개선에 해당하는가</td></tr><tr><td>데이터 계보</td><td>누가, 언제, 어떤 법적 근거와 목적으로 수집했는가</td></tr><tr><td>수집 적법성</td><td>위법 수집·불법 유통·출처 불명 데이터가 섞여 있지 않은가</td></tr><tr><td>원본 필요성</td><td>익명·가명정보로는 왜 개발이 어려운가</td></tr><tr><td>개발 목적</td><td>법정 목적요건이 실제 목적에 포함되는가</td></tr><tr><td>권익침해</td><td>부당한 권익침해 위험이 현저히 낮다고 설명할 수 있는가</td></tr><tr><td>데이터 최소화</td><td>학습에 불필요한 필드를 삭제하거나 가명화할 수 있는가</td></tr><tr><td>외부업체</td><td>처리위탁인가, 제3자 제공인가</td></tr><tr><td>국외이전</td><td>국외 처리위탁인가, 국외 제3자 제공인가</td></tr><tr><td>안전조치</td><td>책임자·내부관리계획·접근권한·범위통제·파기체계가 있는가</td></tr><tr><td>고위험성</td><td>민감정보·아동·프로파일링·중대한 결정이 포함되는가</td></tr><tr><td>투명성</td><td>처리방침과 외부 공개에 대비했는가</td></tr><tr><td>권리대응</td><td>열람·정정·삭제·처리정지 요청에 대응할 수 있는가</td></tr><tr><td>사후감독</td><td>승인조건 이행을 지속적으로 입증할 로그와 기록이 있는가</td></tr><tr><td>착수일정</td><td>승인 후 6개월 안에 실제 처리를 시작할 수 있는가</td></tr></tbody></table></div><p class="ni-table-hint">표는 좌우로 스크롤하여 확인할 수 있습니다.</p>
<h3>시행령안에 의견을 제출할 수도 있습니다</h3>
<p>이번 시행령안에 의견이 있는 기관·단체·개인은 <strong>2027년 1월 4일까지</strong> 국민참여입법센터, 개인정보위 전자우편 또는 우편 등을 통해 의견을 제출할 수 있습니다.{cite(2,3)}</p>
<h3>LAW NOAH Analysis — 규제 완화보다 ‘승인형 데이터 이용제도’에 가깝습니다</h3>
<p>개인정보자기결정권은 자신에 관한 정보가 언제, 누구에게, 어느 범위까지 알려지고 이용될 것인지를 정보주체가 스스로 결정하는 권리입니다. 대법원은 이를 인간의 존엄과 가치, 행복추구권 및 사생활의 비밀과 자유에서 도출되는 기본권으로 설명합니다.{cite(7)}</p>
<p>개정법은 정보주체의 개별 동의만으로 해결하기 어려운 AI 개발에 명시적인 데이터 이용통로를 만들었지만, 그 대가로 <strong>개인정보위 사전심의 → 고위험 사건의 위험요인평가 → 조건부 승인 → 일부 조항 적용제외에 관한 별도 심의 → 처리방침 공개 → 심의결과 공개 → 주기적 감독 → 요건 위반 시 처리 전부 제한</strong>이라는 통제구조를 결합했습니다.</p>
<p>기업은 “동의를 받지 않아도 되는가”보다 원 개인정보의 실제 필요성, 법정 목적요건, 낮은 권리침해 위험, 외부 개발사·클라우드를 포함한 데이터 흐름, 승인범위의 기술적 통제와 지속적인 입증 가능성을 먼저 검토해야 합니다.</p>
<p>AI 특례의 핵심은 개인정보처리방침 문구 몇 줄이 아니라 <strong>데이터 출처, 모델 목적, 외부 위탁, 국외이전, 접근권한, 위험평가와 파기를 하나로 연결한 AI 데이터 거버넌스</strong>입니다.</p>''',
    ),
]

EN_SECTIONS = [
    (
        "01. Effective date and covered AI development",
        f'''<h3>1. The regime takes effect on 9 March 2027</h3><p>Act No. 21910 was promulgated on 8 September 2026 and takes effect on <strong>9 March 2027</strong>.{cite(1)}</p>
<h3>2. The definition of AI technology is linked to Korea’s AI Basic Act</h3><p>The amended PIPA adopts the definition of AI technology used in the AI Basic Act rather than creating an independent definition. The scope of this special regime is therefore connected to that statutory concept.{cite(1)}</p>
<h3>3. Performance improvement is covered as well as initial development</h3><p>The statute covers both development and <strong>performance improvement</strong>. Additional training, fine-tuning and performance enhancement may therefore fall within the regime, but operational use of a completed system for hiring, credit, advertising or customer decisions is not automatically authorised by this provision alone.</p>''',
    ),
    (
        "02. Four core statutory conditions",
        f'''<h3>1. The data must have been lawfully collected</h3><p>Article 28-12 concerns personal data lawfully collected under PIPA or another statute. It does not retroactively cure unlawful collection or illicit acquisition.{cite(1)}</p><p>The Supreme Court has likewise held that a party processing unlawfully circulated personal data for an operational personal-data file does not thereby escape controller responsibility.{cite(6)}</p><p>The earlier “Lee Luda” enforcement action illustrates the pre-amendment risk of reusing conversation data for another AI service without a proper legal basis.{cite(5)}</p>
<h3>2. Anonymous or pseudonymised data must be insufficient for the development</h3><p>The controller must show that, considering the nature of text, image, audio or other data and its relevance to the development, the AI cannot practicably be developed using anonymous or pseudonymised information.{cite(1)}</p><p>Convenience or a modest performance gain should not be treated as automatically satisfying this condition. Existing pseudonymised-data mechanisms should be considered first where they can achieve the purpose.</p>
<h3>3. Enhanced safeguards are required</h3><p>The statute requires technical, organisational and physical safeguards suited to the processing environment. The draft Enforcement Decree adds a responsible officer and internal plan, controls preventing use outside the approved scope, restricted access and destruction when the need ends.{cite(1,2,3)}</p><div class="ni-table-wrap" role="region" aria-label="Enhanced safeguards" tabindex="0"><table><thead><tr><th>Safeguard</th><th>Principal requirement</th></tr></thead><tbody><tr><td>Accountability</td><td>Designated officer and internal management plan</td></tr><tr><td>Scope control</td><td>Prevent use outside the PIPC-approved scope</td></tr><tr><td>Access control</td><td>Restrict and control access rights</td></tr><tr><td>End-of-use management</td><td>Destroy data when its necessity ends</td></tr></tbody></table></div><p class="ni-table-hint">Scroll horizontally to view the table.</p>
<h3>4. The statutory purpose condition and low rights-infringement risk must both be satisfied</h3><p>The AI-development purpose must <strong>include</strong> either advancement of the public interest, or protection of the interests of the data subject or a third party, or advancement of a social interest. The risk of unjustifiably infringing the interests of the data subject or a third party must also be markedly low.{cite(1)}</p><p>Commercial objectives may coexist with those purposes, but a private business objective by itself is not enough.</p>''',
    ),
    (
        "03. Distinguishing outsourcing from third-party disclosure",
        f'''<h3>1. The direct statutory permission concerns different-purpose use</h3><p>Article 28-12 directly permits a controller to <strong>use</strong> lawfully collected personal data for a different AI-development purpose. It should not be read as automatically authorising disclosure to another company for that company’s independent business purposes.{cite(1)}</p>
<h3>2. Genuine processing outsourcing requires separate analysis</h3><p>The Supreme Court distinguishes third-party provision from processing outsourcing by considering the acquisition purpose and method, payment, substantive supervision and who has the real need to use the data.{cite(4)}</p><p>An external AI developer acting only under the controller’s direction for the approved project may be a processor. Article 26 duties on documentation, publication, instruction and supervision remain relevant because Article 26 is not listed among the potentially disapplied provisions.</p>
<h3>3. Further use of lawfully received data remains an interpretive issue</h3><p>Article 19 is among the provisions that may be disapplied, raising a possible question about data lawfully received from another controller. Current PIPC explanations, however, focus on the original lawful collector, and the operative permission is framed as different-purpose “use”. Until detailed operational guidance is available, the regime should not be presented as broadly authorising inter-company data transfers.{cite(3)}</p>''',
    ),
    (
        "04. PIPC review and risk-factor assessment",
        f'''<h3>1. Internal self-assessment is not enough</h3><p>The controller must obtain advance <strong>PIPC deliberation and resolution</strong>. The Commission may attach conditions needed to protect rights and ensure safe processing.{cite(1)}</p>
<h3>2. The draft Decree establishes specialist review</h3><p>The draft provides for specialist preliminary review reflecting expertise in AI and data protection.{cite(2,3)}</p><p>Applications are therefore likely to require technical materials on model architecture, development stages, data fields and flows, the limits of anonymisation or pseudonymisation, security, intended output use and impacts on data subjects.</p>
<h3>3. Higher-risk cases require a risk-factor assessment</h3><p>Not every application requires one. The statute and draft Decree target cases involving sensitive or unique identifying information, specially protected subjects such as children, continuous monitoring or profiling, or systems expected to support decisions materially affecting rights.{cite(1,2,3)}</p><div class="ni-table-wrap" role="region" aria-label="Risk-factor assessment categories" tabindex="0"><table><thead><tr><th>Category</th><th>Examples</th><th>Review focus</th></tr></thead><tbody><tr><td>Sensitive or unique identifying data</td><td>Health, biometric data, resident registration numbers</td><td>Necessity, minimisation, leakage and re-identification</td></tr><tr><td>Specially protected subjects</td><td>Children’s voice, video or learning behaviour</td><td>Vulnerability and long-term effects</td></tr><tr><td>Continuous observation, tracking or prediction</td><td>Behaviour analysis and profiling</td><td>Surveillance, inference, bias and error</td></tr><tr><td>Decisions materially affecting rights</td><td>Hiring, credit, insurance, welfare, education or healthcare</td><td>Discrimination, exclusion, explainability and human intervention</td></tr></tbody></table></div><p class="ni-table-hint">Scroll horizontally to view the table.</p>
<h3>4. Similar cases may receive streamlined review</h3><p>Review may be simplified where the development purpose, data type and scope, processing method and environment do not materially differ from an earlier case and existing standards and conditions can be applied. New or substantially increased risks prevent simplification.{cite(2,3)}</p><p>The official materials currently checked do not establish a statutory 30-day period for first cases or 15 days for similar cases. Businesses should not plan on those figures as guaranteed legal deadlines.</p>''',
    ),
    (
        "05. Selected PIPA provisions may be disapplied, but not automatically",
        f'''<p>Within the approved scope, and only after a separate PIPC deliberation and resolution, the following provisions may be disapplied.{cite(1)}</p><div class="ni-table-wrap" role="region" aria-label="Potentially disapplied provisions" tabindex="0"><table><thead><tr><th>Article</th><th>Subject</th><th>Effect</th></tr></thead><tbody><tr><td>18</td><td>Restrictions on use beyond purpose and third-party provision</td><td>Partial relaxation for approved use</td></tr><tr><td>19</td><td>Restrictions on a recipient’s further use or provision</td><td>Possible relaxation within approved scope</td></tr><tr><td>20</td><td>Notice of collection source</td><td>Separate decision required</td></tr><tr><td>20-2</td><td>Notice of use and provision history</td><td>Separate decision required</td></tr><tr><td>23</td><td>Sensitive information</td><td>Possible disapplication within scope</td></tr><tr><td>24</td><td>Unique identifying information</td><td>Possible disapplication within scope</td></tr><tr><td>24-2</td><td>Resident registration numbers</td><td>Possible disapplication within scope</td></tr><tr><td>25</td><td>Fixed visual-information devices</td><td>Possible disapplication within scope</td></tr><tr><td>25-2</td><td>Mobile visual-information devices</td><td>Possible disapplication within scope</td></tr><tr><td>28-8</td><td>Overseas transfer</td><td>Only for overseas processing outsourcing</td></tr></tbody></table></div><p class="ni-table-hint">Scroll horizontally to view the table.</p>
<h3>1. Overseas processing outsourcing is different from overseas third-party provision</h3><p>Using an overseas cloud or development processor may qualify for a decision to disapply Article 28-8. Transfer to an independent overseas third party for its own purposes is not expressly included. Even outsourcing is not automatically exempt.</p>
<h3>2. Data-subject rights appear to continue in principle</h3><p>Articles 35 and following on access, correction, deletion and suspension are not listed. The text therefore supports the interpretation that these rights continue in principle, subject to future operational guidance and the concrete processing structure.</p>
<h3>3. Processing outside the approved scope falls back under the general rules</h3><p>Disapplication operates only within the Article 28-12 approved scope. Processing outside the approved data fields, model, purpose, environment or use may lose the benefit of the regime and separately violate ordinary PIPA restrictions.</p>''',
    ),
    (
        "06. Disclosure, supervision and processing restrictions continue after approval",
        f'''<h3>1. The privacy policy must be updated</h3><p>The controller must include the purpose and type of the special-regime processing in its privacy policy.{cite(1)}</p>
<h3>2. Review results are published</h3><p>The PIPC must publish the applicant and principal content, and a summary of any risk-factor assessment.{cite(1)}</p>
<h3>3. The PIPC conducts ongoing supervision</h3><p>The Commission must periodically supervise compliance and may request materials needed for that purpose.{cite(1)}</p>
<h3>4. Five statutory events require restriction of all processing</h3><ol><li>Obtaining review by fraud or other improper means</li><li>No longer satisfying Article 28-12 conditions</li><li>Failing to satisfy PIPC-imposed conditions</li><li>Without special reason, failing to begin processing <strong>within six months after receiving the PIPC’s deliberation and resolution</strong></li><li>A material change making the development purpose clearly impossible</li></ol><p>Where one of these events occurs, the Commission must restrict <strong>all</strong> relevant processing.{cite(1)}</p><p>The six-month commencement rule should shape project timing. An application filed before infrastructure, personnel, contracts and security are ready can create a mandatory restriction risk if processing does not start <strong>within six months after receiving the PIPC’s deliberation and resolution</strong>.</p>''',
    ),
    (
        "07. Pre-application checklist for businesses",
        f'''<div class="ni-table-wrap" role="region" aria-label="AI personal-data special-regime checklist" tabindex="0"><table><thead><tr><th>Area</th><th>Core question</th></tr></thead><tbody><tr><td>AI scope</td><td>Does the project constitute AI development or performance improvement under the AI Basic Act?</td></tr><tr><td>Data lineage</td><td>Who collected the data, when, under what legal basis and for what purpose?</td></tr><tr><td>Lawful collection</td><td>Is any unlawfully collected, illicitly circulated or source-unknown data included?</td></tr><tr><td>Need for identifiable data</td><td>Why are anonymous or pseudonymised data insufficient?</td></tr><tr><td>Purpose</td><td>Does the project genuinely include a statutory purpose?</td></tr><tr><td>Rights risk</td><td>Can the business show that unjustified infringement risk is markedly low?</td></tr><tr><td>Minimisation</td><td>Can unnecessary fields be removed or pseudonymised?</td></tr><tr><td>External provider</td><td>Is the arrangement outsourcing or third-party provision?</td></tr><tr><td>Overseas transfer</td><td>Is it overseas outsourcing or overseas third-party provision?</td></tr><tr><td>Safeguards</td><td>Are accountability, access, scope control, logging and deletion in place?</td></tr><tr><td>High risk</td><td>Are sensitive data, children, profiling or consequential decisions involved?</td></tr><tr><td>Transparency</td><td>Are privacy-policy and public-disclosure obligations prepared?</td></tr><tr><td>Rights requests</td><td>Can access, correction, deletion and suspension requests be handled?</td></tr><tr><td>Supervision</td><td>Can compliance with conditions be continuously evidenced?</td></tr><tr><td>Timing</td><td>Can processing actually begin within six months after approval?</td></tr></tbody></table></div><p class="ni-table-hint">Scroll horizontally to view the table.</p>
<h3>Comments may be submitted on the draft Decree</h3><p>Institutions, organisations and individuals may submit comments until <strong>4 January 2027</strong> through the national legislative-participation system or the PIPC’s stated channels.{cite(2,3)}</p>
<h3>LAW NOAH Analysis — this is closer to an approval-based data-use regime than simple deregulation</h3><p>The Supreme Court describes informational self-determination as the right to decide when, to whom and to what extent personal information is known and used.{cite(7)}</p><p>The amendment creates a legal path for AI development that may be difficult to achieve through individual consent, but combines it with advance PIPC review, risk assessment for higher-risk cases, conditional approval, separate decisions on disapplication, privacy-policy and public disclosure, ongoing supervision and mandatory full restriction when conditions fail.</p><p>The practical question is therefore not only whether consent can be avoided. Businesses must show why original personal data are necessary, how the statutory purpose and low rights risk are satisfied, how processors and overseas flows are structured, and how the approved scope can be technically enforced and continuously evidenced.</p>''',
    ),
]

KO_SOURCE_LABELS = [
    "「개인정보 보호법」 법률 제21910호 개정문 및 부칙",
    "개인정보보호위원회공고 제2026-152호 시행령 일부개정령안 입법예고",
    "개인정보보호위원회, 「개인정보 보호법 인공지능 특례 세부 기준 마련」",
    "대법원 2017. 4. 7. 선고 2016도13263 판결",
    "개인정보보호위원회 이루다 개발사 제재자료 및 의결서",
    "대법원 2026. 4. 16. 선고 2026도477 판결",
    "대법원 2016. 3. 10. 선고 2012다105482 판결",
]
EN_SOURCE_LABELS = [
    "Personal Information Protection Act, Act No. 21910 — amendment and supplementary provisions",
    "PIPC Notice No. 2026-152 — draft Enforcement Decree amendment",
    "PIPC, detailed standards for the PIPA AI special regime",
    "Supreme Court, 7 April 2017, 2016Do13263 — outsourcing and third-party provision",
    "PIPC enforcement decision concerning the Lee Luda developer",
    "Supreme Court, 16 April 2026, 2026Do477",
    "Supreme Court, 10 March 2016, 2012Da105482 — informational self-determination",
]


def esc_attr(text: str) -> str:
    return text.replace("&", "&amp;").replace('"', "&quot;")


def build_main(lang: str, title: str, summary: str, sections: list[tuple[str, str]], labels: list[str]) -> str:
    ko = lang == "ko"
    toc = "".join(f'<li><a href="#section-{i}">{heading}</a></li>' for i, (heading, _) in enumerate(sections, 1))
    body = "\n".join(f'<h2 id="section-{i}">{heading}</h2>{content}' for i, (heading, content) in enumerate(sections, 1))
    sources = "".join(
        f'<li id="source-{i}"><a href="{url}" target="_blank" rel="noopener noreferrer">{label} ↗</a></li>'
        for i, (url, label) in enumerate(zip(SOURCES, labels), 1)
    )
    if ko:
        breadcrumb = '<li><a href="/index.html">홈</a></li><li><a href="/note.html">인사이트</a></li><li>기술·개인정보</li>'
        meta = f'<span>LAW NOAH INSIGHTS</span><span>기술·개인정보</span><span>최초 게시 {DATE}</span>'
        author = f'<span>작성·검토 <a href="/attorney.html">김보경 변호사</a></span><span>최종 수정 <time datetime="{DATE}">{DATE}</time></span><span>최종 검토 <time datetime="{DATE}">{DATE}</time></span>'
        keypoints = '<aside class="ni-keypoints"><h2>핵심 요약</h2><ul><li><strong>2027년 3월 9일</strong>부터 AI 개발·성능개선을 위한 개인정보 특례가 시행됩니다.</li><li>익명·가명정보로 개발하기 어렵고, 강화된 안전조치와 법정 목적요건을 갖춰야 합니다.</li><li>개인정보위의 <strong>사전 심의·의결</strong>이 필수이며 고위험 사건에는 위험요인평가가 추가됩니다.</li><li>일부 조항 적용제외는 별도 심의가 필요하고 승인범위 안에서만 가능합니다.</li><li>승인 후에도 공개·감독·6개월 착수기한과 처리제한이 이어집니다.</li></ul></aside>'
        note = '<div class="ni-editor-note"><p>이 글은 2026년 11월 30일 현재 공포된 법률 제21910호와 입법예고된 시행령 개정안을 기준으로 작성한 일반적인 법률정보입니다. 위험요인평가 대상, 강화된 안전조치, 전문위원회와 유사사례 간소화 등 시행령 관련 내용은 최종 공포 과정에서 변경될 수 있습니다.</p></div>'
        bottom = '<div class="ni-article-bottom"><a href="/note.html">← 인사이트 목록</a><a href="/contact.html">LAW NOAH 상담문의 →</a></div>'
        toc_label, source_label = "이 글의 목차", "근거자료"
    else:
        breadcrumb = '<li><a href="/en/index.html">Home</a></li><li><a href="/en/note.html">Insights</a></li><li>Technology &amp; Privacy</li>'
        meta = f'<span>LAW NOAH INSIGHTS</span><span>Technology &amp; Privacy</span><span>Published {DATE}</span>'
        author = f'<span>Written and reviewed by <a href="/en/attorney.html">Bo-Gyeong Kim, Attorney</a></span><span>Last updated <time datetime="{DATE}">{DATE}</time></span><span>Last reviewed <time datetime="{DATE}">{DATE}</time></span>'
        keypoints = '<aside class="ni-keypoints"><h2>Key points</h2><ul><li>The AI special regime takes effect on <strong>9 March 2027</strong>.</li><li>Original personal data must be necessary because anonymous or pseudonymised data are insufficient.</li><li>Advance <strong>PIPC deliberation and resolution</strong> are required, with risk assessment for higher-risk cases.</li><li>Disapplication of selected PIPA provisions requires a separate decision and operates only within the approved scope.</li><li>Disclosure, supervision, a six-month commencement rule and processing restrictions continue after approval.</li></ul></aside>'
        note = '<div class="ni-editor-note"><p>This article is general legal information based on Act No. 21910 and the draft Enforcement Decree available as of 30 November 2026. Draft-Decree provisions may change before final promulgation. This English version is an explanatory translation of the approved Korean article and is not an official translation of Korean law.</p></div>'
        bottom = '<div class="ni-article-bottom"><a href="/en/note.html">← Insights</a><a href="/en/contact.html">Contact LAW NOAH →</a></div>'
        toc_label, source_label = "Article contents", "Sources"
    return f'<main id="main-content"><header class="ni-article-head"><ol class="ni-breadcrumb">{breadcrumb}</ol><div class="ni-article-meta">{meta}</div><h1>{title}</h1><p class="ni-article-summary">{summary}</p><div class="ni-author-line">{author}</div></header><div class="ni-layout"><details class="ni-toc" open=""><summary>{toc_label}</summary><nav aria-label="{toc_label}"><ol>{toc}<li><a href="#sources">{source_label}</a></li></ol></nav></details><article class="ni-body">{keypoints}{body}<section class="ni-sources" id="sources"><h2>{source_label}</h2><ol>{sources}</ol></section>{note}{bottom}</article></div></main>'


def transform_detail(template_path: Path, output_path: Path, lang: str, title: str, desc: str, summary: str, sections: list[tuple[str, str]], labels: list[str]) -> None:
    html = template_path.read_text(encoding="utf-8").replace("2026-ai-virtual-person-advertising", SLUG)
    path = f"/insights/{SLUG}" if lang == "ko" else f"/en/insights/{SLUG}"
    html = re.sub(r"<title>[\s\S]*?</title>", f"<title>{title} | Law Office Noah</title>", html, count=1)
    html = re.sub(r'<meta content="[^"]*" name="description"/>', f'<meta content="{esc_attr(desc)}" name="description"/>', html, count=1)
    html = re.sub(r'<link href="https://lawnoah\.com/[^"]+" rel="canonical"/>', f'<link href="https://lawnoah.com{path}" rel="canonical"/>', html, count=1)
    html = re.sub(r'<link href="https://lawnoah\.com/insights/[^"]+" hreflang="ko" rel="alternate"/>', f'<link href="https://lawnoah.com/insights/{SLUG}" hreflang="ko" rel="alternate"/>', html, count=1)
    html = re.sub(r'<link href="https://lawnoah\.com/en/insights/[^"]+" hreflang="en" rel="alternate"/>', f'<link href="https://lawnoah.com/en/insights/{SLUG}" hreflang="en" rel="alternate"/>', html, count=1)
    html = re.sub(r'<meta content="[^"]*" property="og:title"/>', f'<meta content="{esc_attr(title)} | Law Office Noah" property="og:title"/>', html, count=1)
    html = re.sub(r'<meta content="[^"]*" property="og:description"/>', f'<meta content="{esc_attr(desc)}" property="og:description"/>', html, count=1)
    html = re.sub(r'<meta content="https://lawnoah\.com/[^"]+" property="og:url"/>', f'<meta content="https://lawnoah.com{path}" property="og:url"/>', html, count=1)
    ld = {
        "@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
        "inLanguage": lang, "datePublished": DATE, "dateModified": DATE,
        "mainEntityOfPage": {"@type": "WebPage", "@id": f"https://lawnoah.com{path}"},
        "author": {"@type": "Person", "name": "김보경" if lang == "ko" else "Bo-Gyeong Kim", "url": "https://lawnoah.com/attorney" if lang == "ko" else "https://lawnoah.com/en/attorney"},
        "publisher": {"@type": "Organization", "name": "Law Office Noah", "url": "https://lawnoah.com/", "logo": {"@type": "ImageObject", "url": "https://lawnoah.com/assets/logo-burgundy-stacked.png"}},
        "citation": SOURCES, "image": "https://lawnoah.com/assets/hero-profile.jpg",
    }
    html = re.sub(r'<script type="application/ld\+json">[\s\S]*?</script>', f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False, indent=2)}</script>', html, count=1)
    html = re.sub(r'<main id="main-content">[\s\S]*?</main>', build_main(lang, title, summary, sections, labels), html, count=1)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")


CARD_RE = re.compile(r'<a class="ni-card" href="[^"]+">[\s\S]*?</a>')


def cards_from(text: str) -> list[str]:
    return CARD_RE.findall(text)


def renumber(cards: list[str]) -> list[str]:
    return [re.sub(r'<span class="ni-card-number">\d+</span>', f'<span class="ni-card-number">{i:02d}</span>', card) for i, card in enumerate(cards, 1)]


def pager(lang: str, page: int, total: int) -> str:
    en = lang == "en"
    parts: list[str] = []
    if page > 1:
        previous = ("/en/note.html" if en else "/note.html") if page == 2 else (f"/en/note-page-{page-1}.html" if en else f"/note-page-{page-1}.html")
        parts.append(f'<a href="{previous}">← {"Previous" if en else "이전"}</a>')
    parts.append(f'<span>{page} / {total}</span>')
    if page < total:
        following = f"/en/note-page-{page+1}.html" if en else f"/note-page-{page+1}.html"
        parts.append(f'<a href="{following}">{"Next" if en else "다음"} →</a>')
    return '<nav aria-label="Pagination" class="ni-pager">' + "".join(parts) + "</nav>"


def repaginate(lang: str, new_card: str) -> tuple[list[Path], list[str]]:
    prefix = "en/" if lang == "en" else ""
    old_paths = [ROOT / f"{prefix}note.html"] + [ROOT / f"{prefix}note-page-{i}.html" for i in range(2, 7)]
    existing = [card for path in old_paths for card in cards_from(path.read_text(encoding="utf-8"))]
    all_cards = renumber([new_card] + existing)
    assert len(all_cards) == 25
    total_pages = math.ceil(len(all_cards) / 4)
    written: list[Path] = []
    for page in range(1, total_pages + 1):
        path = ROOT / (f"{prefix}note.html" if page == 1 else f"{prefix}note-page-{page}.html")
        if path.exists():
            html = path.read_text(encoding="utf-8")
        else:
            source = ROOT / f"{prefix}note-page-6.html"
            html = source.read_text(encoding="utf-8").replace(f"{prefix}note-page-6", f"{prefix}note-page-{page}")
        if lang == "ko":
            html = re.sub(r'(<div class="ni-list-head"><h2>전체 인사이트</h2><p>)\d+개 리포트(</p></div>)', r'\g<1>25개 리포트\g<2>', html)
        else:
            html = re.sub(r'(<div class="ni-list-head"><h2>All insights</h2><p>)\d+ reports(</p></div>)', r'\g<1>25 reports\g<2>', html)
        page_cards = all_cards[(page - 1) * 4: page * 4]
        html = re.sub(r'<div class="ni-cards">[\s\S]*?</div><nav aria-label="Pagination" class="ni-pager">[\s\S]*?</nav>', f'<div class="ni-cards">{"".join(page_cards)}</div>{pager(lang, page, total_pages)}', html, count=1)
        path.write_text(html, encoding="utf-8")
        written.append(path)
    return written, all_cards


def update_topic(lang: str, new_card: str) -> int:
    path = ROOT / ("en/insights/topics/technology.html" if lang == "en" else "insights/topics/technology.html")
    html = path.read_text(encoding="utf-8")
    cards = renumber([new_card] + cards_from(html))
    html = re.sub(r'<div class="ni-cards">[\s\S]*?</div></section>', f'<div class="ni-cards">{"".join(cards)}</div></section>', html, count=1)
    if lang == "ko":
        html = re.sub(r'(<div class="ni-list-head"><h2>기술·개인정보</h2><p>)\d+개 리포트(</p></div>)', rf'\g<1>{len(cards)}개 리포트\g<2>', html)
    else:
        html = re.sub(r'(<div class="ni-list-head"><h2>Technology &amp; Privacy</h2><p>)\d+ reports(</p></div>)', rf'\g<1>{len(cards)} reports\g<2>', html)
    path.write_text(html, encoding="utf-8")
    return len(cards)


def main() -> None:
    transform_detail(ROOT / "insights/2026-ai-virtual-person-advertising.html", ROOT / f"insights/{SLUG}.html", "ko", KO_TITLE, KO_DESC, KO_SUMMARY, KO_SECTIONS, KO_SOURCE_LABELS)
    transform_detail(ROOT / "en/insights/2026-ai-virtual-person-advertising.html", ROOT / f"en/insights/{SLUG}.html", "en", EN_TITLE, EN_DESC, EN_SUMMARY, EN_SECTIONS, EN_SOURCE_LABELS)

    ko_card = f'<a class="ni-card" href="/insights/{SLUG}.html"><div class="ni-card-meta"><span>기술·개인정보</span><span>{DATE}</span></div><h3>{KO_TITLE}</h3><p>{KO_SUMMARY}</p><div class="ni-card-footer"><span>리포트 읽기 →</span><span class="ni-card-number">01</span></div></a>'
    en_card = f'<a class="ni-card" href="/en/insights/{SLUG}.html"><div class="ni-card-meta"><span>Technology &amp; Privacy</span><span>{DATE}</span></div><h3>{EN_TITLE}</h3><p>{EN_SUMMARY}</p><div class="ni-card-footer"><span>Read report →</span><span class="ni-card-number">01</span></div></a>'

    ko_paths, ko_cards = repaginate("ko", ko_card)
    en_paths, en_cards = repaginate("en", en_card)
    assert [len(cards_from(p.read_text(encoding="utf-8"))) for p in ko_paths] == [4, 4, 4, 4, 4, 4, 1]
    assert [len(cards_from(p.read_text(encoding="utf-8"))) for p in en_paths] == [4, 4, 4, 4, 4, 4, 1]
    assert len({re.search(r'href="([^"]+)"', c).group(1) for c in ko_cards}) == 25
    assert len({re.search(r'href="([^"]+)"', c).group(1) for c in en_cards}) == 25

    assert update_topic("ko", ko_card) == 3
    assert update_topic("en", en_card) == 3

    manifest_path = ROOT / ".insights-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in [f"insights/{SLUG}.html", f"en/insights/{SLUG}.html", "note-page-7.html", "en/note-page-7.html"]:
        if item not in manifest["paths"]:
            manifest["paths"].append(item)
    manifest["paths"].sort()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sitemap_path = ROOT / "sitemap.xml"
    sitemap = sitemap_path.read_text(encoding="utf-8")
    urls = [
        f"https://lawnoah.com/insights/{SLUG}",
        f"https://lawnoah.com/en/insights/{SLUG}",
        "https://lawnoah.com/note-page-7",
        "https://lawnoah.com/en/note-page-7",
    ]
    entries = []
    for url in urls:
        if f"<loc>{url}</loc>" not in sitemap:
            entries.append(f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{DATE}</lastmod>\n  </url>")
    if entries:
        sitemap = sitemap.replace("</urlset>", "\n".join(entries) + "\n</urlset>")
    sitemap_path.write_text(sitemap, encoding="utf-8")

    ko_detail = (ROOT / f"insights/{SLUG}.html").read_text(encoding="utf-8")
    en_detail = (ROOT / f"en/insights/{SLUG}.html").read_text(encoding="utf-8")
    assert ko_detail.count('<h2 id="section-') == 7
    assert en_detail.count('<h2 id="section-') == 7
    assert ko_detail.count('<li id="source-') == 7
    assert en_detail.count('<li id="source-') == 7
    assert "법이 정한 목적요건과 낮은 권리침해 위험을 충족해야 합니다" in ko_detail
    assert ko_detail.count("개인정보위의 심의·의결을 받은 날부터 6개월 이내") == 2
    assert "2026-ai-virtual-person-advertising" not in ko_detail
    assert "2026-ai-virtual-person-advertising" not in en_detail
    assert f'https://lawnoah.com/insights/{SLUG}' in ko_detail
    assert f'https://lawnoah.com/en/insights/{SLUG}' in en_detail


if __name__ == "__main__":
    main()
