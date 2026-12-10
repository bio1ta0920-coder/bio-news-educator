# 붙은 논문이 기사와 맞는지 가려낸 결과 (root ↔ 언론 짝 검사)

`source_first_out/risky_pairs.json` 의 84쌍을 모두 눈으로 비교하고, 어긋남·의심으로 본 것은 후보 DOI 제목을 Crossref로 찾아 더 맞는 논문을 확인했습니다. 글은 하나도 고치지 않았습니다.

- 맞음: 36편
- 의심: 12편
- 어긋남: 36편

| 번호 | 판정 | 언론 제목(앞 40자) | 붙은 논문 제목(앞 40자) | 더 맞는 후보 DOI와 제목 | 까닭 |
| --- | --- | --- | --- | --- | --- |
| 2026-06-01-1 | 맞음 | Scientists discover inherited traits tha… | Non-Mendelian inheritance of DNA methyla… | — | 멘델 법칙을 벗어난 유전 = 쥐 DNA 메틸화 비멘델 유전, 같은 연구 |
| 2026-06-01-2 | 맞음 | The forgotten organ that could predict h… | Thymic health consequences in adults | — | "잊힌 장기"가 가슴샘(thymus), 수명 예측 — 같은 연구 |
| 2026-06-01-3 | 맞음 | This drug delayed rheumatoid arthritis f… | Long-term outcomes of abatacept in indiv… | — | 류마티스 지연 약 = 아바타셉트 ALTO 시험, 같은 연구 |
| 2026-06-04-2 | 맞음 | Scientists finally crack an “undruggable… | Daraxonrasib or Chemotherapy in Previous… | — | "난치" 췌장암 표적 = 다락소나십(RAS 억제제) NEJM 시험, 같은 연구 |
| 2026-06-05-2 | 어긋남 | Precise genome editing of human embryos … | Enabling CRISPR-mediated homology-direct… | 10.64898/2026.05.30.728989 — Efficient base editing and development in human embryos without chromosomal alterations | 언론은 사람 배아 교정인데 붙은 논문은 체내 체세포 HDR |
| 2026-06-05-4 | 어긋남 | Briefing chat: Spinosaurs with salt glan… | Activation of sleep’s ultradian oscillat… | (없음) | 언론은 스피노사우루스 소금샘인데 붙은 논문은 멜라토닌과 수면 진동자. 후보에도 고생물학 논문이 없음 |
| 2026-06-06-5 | 의심 | The supplements older adults actually ne… | Vitamin B 12 deficiency in older people:… | 10.3945/an.116.013474 — Nutritional Considerations for Healthy Aging and Reduction in Age-Related Chronic Disease | 노인 영양제 전반을 다루는 기사에 비타민 B12 한 편만 붙음 — 분야는 맞으나 범위가 좁다 |
| 2026-06-19-2 | 어긋남 | Cell transplant across the tree of life … | The oldest known elephant butchery event | 10.1038/s41586-026-10643-z — A blastoporal organizer in a ctenophore | 언론은 유즐동물 세포 이식과 동물 기원인데 붙은 논문은 코끼리 도축 유적 |
| 2026-06-19-3 | 어긋남 | Daily briefing: The proteins that protec… | Domestic goats can follow the direction … | (없음) | 돌연변이를 막는 단백질 이야기에 염소의 사람 목소리 방향 인지 논문이 붙음. 후보에 대체 논문 없음 |
| 2026-06-20-1 | 맞음 | A long-lived butterfly’s secret to grace… | Evolution of increased longevity and slo… | — | 오래 사는 나비 = 열대 나비속의 수명 연장·노화 지연 진화, 같은 연구 |
| 2026-06-26-4 | 맞음 | ‘Edited’ human embryos reveal secrets of… | Efficient base editing and development i… | — | 교정된 사람 배아 = 염색체 이상 없는 염기교정 배아 발달, 같은 연구 |
| 2026-07-12-2 | 의심 | Why the human body has so many design fl… | Anthropological Perspectives on Low Back… | 10.1016/j.smim.2018.02.005 — The immunological functions of the Appendix: An example of redundancy? | 인체 설계 결함 전반을 다루는 기사에 허리 통증·이족보행 논문 한 편만 붙음 — 사례 하나라 확신 어려움 |
| 2026-07-14-4 | 의심 | Epigenetic editing makes its mark | Epigenetic editing of Cartpt promotes ac… | 10.1038/s41573-025-01323-0 — Epigenetic editing: from concept to clinic | 분야(후성유전 편집)는 같지만 일반 해설 기사에 코카인 기억 프리프린트 한 편이 붙어 어색함 |
| 2026-07-15-2 | 맞음 | DNA-shredding CRISPR enzyme takes aim at… | Targeting cancer-specific mutations with… | — | RNA로 작동하는 염색질 절단으로 암 특이 변이 공격 — 같은 연구 |
| 2026-07-18-3 | 맞음 | Man’s ability to make sperm restored aft… | First successful transplant of human imm… | — | 고환 조직 이식으로 정자 생성 회복 — 같은 연구 |
| 2026-07-21-4 | 어긋남 | Daily briefing: CRISPR gets an AI-design… | Bioarchaeological reassessment of Dahshu… | 10.1126/science.aed6123 — Structure and evolution-guided design of minimal RNA-guided nucleases | AI가 설계한 CRISPR 기사인데 붙은 논문은 다흐슈르 왕실 유골 재분석 |
| 2026-07-25-2 | 어긋남 | Personalized gene therapy relieves sever… | Rapid global growth and intensification … | 10.1038/s41591-026-04527-y — Individualized antisense oligonucleotides for SCN2A-related developmental epileptic encephalopathy | 맞춤 유전자치료·뇌전증 기사인데 붙은 논문은 뎅기열 세계 부담 |
| 2026-08-01-3 | 어긋남 | Daily briefing: ‘Raygun’ AI can shrink o… | A digitally controlled silicon quantum p… | 10.1038/s41586-026-10842-8 — Miniaturizing and modifying natural proteins with Raygun | 단백질 AI Raygun 기사인데 붙은 논문은 실리콘 양자 처리 장치 |
| 2026-08-02-4 | 맞음 | Blood cancer’s genetic warning signs may… | Genomic Evolution of Myeloproliferative … | — | 혈액암 전조 변이 = 골수증식성 신생물 유전체 진화, 같은 연구 |
| 2026-08-04-2 | 어긋남 | Sickle-cell disease linked to prematurel… | Heterogeneity co-evolves with architectu… | 10.1126/scitranslmed.adv0628 — Premature senescence impairs hematopoietic stem cell function during sickle cell disease in mice and humans | 겸상적혈구증·조기 노화 줄기세포 기사인데 붙은 논문은 대장암 이질성 |
| 2026-08-07-4 | 맞음 | AI가 세균 잡는 바이러스 생성, 내성균도 감염 | Generative design of novel bacteriophage… | — | AI가 만든 박테리오파지 = 유전체 언어모델로 파지 생성, 같은 연구 |
| 2026-08-17-3 | 의심 | Why are so many dead bumblebees appearin… | Pesticide use negatively affects bumble … | (없음 — 붙은 논문이 후보 중 가장 가깝다) | 뒤영벌·농약이라는 큰 틀은 맞으나 "보도에 꽃등 죽은 벌" 현상과 직접 대응하는지 불확실. 후보는 모두 꿀벌 리뷰 |
| 2026-08-17-4 | 맞음 | This 10-cent heart drug cuts hospitaliza… | Low-dose digoxin in patients with heart … | — | 저용량 디곡신 심부전 RCT = 10센트 심장약, 같은 연구 |
| 2026-08-24-5 | 어긋남 | This shark can live 400 years. Its eyes … | Eye lens radiocarbon reveals centuries o… | 10.1038/s41467-025-67429-6 — The visual system of the longest-living vertebrate, the Greenland shark | 기사의 핵심은 "눈이 늙지 않는다"인데 붙은 논문은 2016년 수명 측정(수정체 방사성탄소) 논문 |
| 2026-08-25-2 | 맞음 | Patient’s own mitochondria injected into… | First intravitreal mitochondrial transpl… | — | 자가 미토콘드리아 유리체내 이식 — 같은 연구 |
| 2026-08-30-4 | 어긋남 | Dogs may hold surprising clues to human … | Life expectancy tables for dogs and cats… | 10.1093/gerona/glaf279 — Dogs and humans share biomarkers of mortality | 개에서 사람 수명 단서 기사인데 붙은 논문은 개·고양이 기대수명 표(배경 자료) |
| 2026-09-03-2 | 어긋남 | Audio long read: Could mending damaged D… | Bistable regulation of adipocyte heterog… | (없음 — 10.1038/s41586-026-11407-5 Collateral mutagenesis…SBS5 가 가장 가까움) | DNA 손상 복구와 수명 연장 오디오 기사인데 붙은 논문은 지방세포 열생성 |
| 2026-09-06-2 | 맞음 | Life uses 4 DNA letters. Scientists just… | Structural basis of transcription of the… | — | 여덟 글자 DNA(hachimoji) 전사 구조 — 같은 연구 |
| 2026-09-06-3 | 어긋남 | Ada Yonath obituary: Crystallographer wh… | Microscopic light-emitting diode integra… | (없음) | 아다 요나트 부고(리보솜)인데 붙은 논문은 마이크로 LED 유체 자기조립. 부고라 근거 논문 자체가 없음 |
| 2026-09-08-2 | 맞음 | The secret life of a cell-cycle gatekeep… | Rb-driven transcription limits its tumou… | — | 유방암 세포주기 관문 = Rb 전사, 같은 연구 |
| 2026-09-17-2 | 어긋남 | Transplanted human brain-tissue takes ro… | Heterogeneity co-evolves with architectu… | (없음) | 사람 뇌조직을 피질 없는 쥐에 이식한 기사인데 붙은 논문은 대장암 이질성. 후보에도 해당 연구 없음 |
| 2026-09-17-5 | 어긋남 | Map of brain ‘microproteins’ could offer… | Prion strain evolution across a species … | 10.1038/s43587-026-01207-x — A microprotein atlas of the human frontal cortex in Alzheimer’s disease | 뇌 "마이크로단백질" 지도 기사인데 붙은 논문은 프리온 균주 진화 |
| 2026-09-20-3 | 맞음 | Molecular computation that rolls energet… | A thermodynamically favoured molecular c… | — | 에너지가 내려가며 작동하는 분자 계산기 — 같은 연구 |
| 2026-09-22-1 | 어긋남 | 'Epigenetic' editing is here: gene-taggi… | Enabling CRISPR-mediated homology-direct… | 10.1038/s41551-026-01802-8 — Development of an investigational epigenetic silencer therapy to transcriptionally inactivate viral DNA in chronic hepatitis B | 후성유전 편집으로 B형 간염 억제 기사인데 붙은 논문은 체내 체세포 HDR |
| 2026-09-25-2 | 의심 | AlphaFold 'goes viral': database adds pr… | Systematic Validation of AlphaFold-Predi… | (없음) | AlphaFold DB에 바이러스 복합체가 추가된 소식인데 붙은 논문은 AlphaFold 상호작용체 검증(LUCIA) — 같은 소식인지 불확실 |
| 2026-09-26-3 | 맞음 | CRISPR could help doctors attack blood c… | CRISPR−Cas9 CD33-deleted allogeneic hema… | — | CD33 제거 공여 세포 이식 + 젬투주맙 = 건강한 세포를 피하는 CRISPR 치료, 같은 연구 |
| 2026-09-27-2 | 맞음 | Anthropic’s AI biolab finds ‘CRISPR-like… | Coevolutionary mining of prokaryotic non… | — | 유전체 언어모델로 찾은 원핵생물 비암호화 요소 = CRISPR 비슷한 DNA, 같은 연구 |
| 2026-09-30-4 | 맞음 | 늙은 심장도 젊은 몸에서 회춘, 장기 기증자 연령 높인다 | Transplanted hearts assimilate the recip… | — | 이식된 심장이 수용자의 생물학적 나이를 따라간다 — 같은 연구 |
| 2026-10-04-5 | 맞음 | Location, location, location: how to edi… | Non-invasive control of gene editing in … | — | 광스위치 Cas12f + 집속초음파 = 원하는 세포에서만 편집, 같은 연구 |
| 2026-10-05-3 | 어긋남 | Tuberculosis treatment has advanced — no… | Lipid kinase PI5P4Kγ suppresses dendriti… | (없음) | 결핵 약제내성 사설인데 붙은 논문은 수지상세포 항암면역 지질인산화효소. 후보는 모두 뉴스 기사라 근거 논문 없음 |
| 2026-10-10-1 | 맞음 | Bacteria turn a virus’ own weapon agains… | Phage proteases activate CBASS antiphage… | — | 파지 프로테아제가 CBASS 면역을 켠다 — 같은 연구 |
| 2026-10-19-5 | 어긋남 | Scientists uncover 3 key brain pathways … | A connectomic approach for subcallosal c… | 10.1176/appi.ajp.20250449 — Connectomic Determinants of Subcallosal Cingulate Deep Brain Stimulation for Depression | "3개 뇌 경로" 새 발견 기사인데 붙은 논문은 2017년 같은 팀의 선행 연구 |
| 2026-10-20-2 | 맞음 | Scientists win 2026 Nobel Prize for cont… | Channelrhodopsin-2, a directly light-gat… | — | 2026 노벨상 광유전학 = 채널로돕신-2 원논문, 적절한 근거 |
| 2026-10-23-1 | 어긋남 | A first for CRISPR: powerful prime editi… | Rapid global growth and intensification … | (없음) | 사람 몸 안에서 프라임 편집 기사인데 붙은 논문은 뎅기열 세계 부담. 후보에도 해당 연구 없음 |
| 2026-10-27-1 | 맞음 | Nerve activity initiates autoimmune hair… | A two-hit mechanism triggers autoimmune … | — | 신경 활동이 자가면역 탈모를 시작한다 — 같은 연구 |
| 2026-10-28-2 | 의심 | 1.7-billion-year-old fossils reveal a cr… | A diverse Palaeoproterozoic microbial ec… | 10.1038/s41586-026-10533-4 — Early fossil eukaryotes were benthic aerobes | 붙은 논문(고원생대 미생물 생태계·진핵생물 기원)도 주제가 맞지만, 17억 년 화석 새 소식의 원논문이 후보 쪽일 가능성 |
| 2026-10-28-3 | 맞음 | Mayo Clinic discovers new ways to fight … | Mitochondrial metabolism and epigenetic … | — | "좀비 세포"(노화세포) SASP 구동 기전 — 같은 연구 |
| 2026-10-29-3 | 맞음 | Clues about complex life come from fresh… | Eukaryotes’ closest relatives are intern… | — | 새로 배양한 고세균이 진핵생물의 가장 가까운 친척 — 같은 연구 |
| 2026-10-30-3 | 맞음 | Genetic variants that alter gene regulat… | Genetic variants shape single-cell chrom… | — | 세포종류별 염색질 접근성과 질병 위험 변이 — 같은 연구 |
| 2026-10-31-5 | 맞음 | 대뇌피질 없는 까마귀, 파리, 원숭이의 같은 계산 | Ultrarapid decision-making in an avian b… | — | 피질 없는 새 뇌의 초고속 의사결정 — 같은 연구 |
| 2026-11-02-4 | 맞음 | Why some “lower-risk” childhood cancers … | High-Risk Rhabdomyosarcomas Feature a Co… | — | 저위험 소아암이 치명적으로 변하는 이유 = 고위험 횡문근육종 수렴 세포 상태, 같은 연구 |
| 2026-11-03-4 | 맞음 | Measles made a stealthy return as anothe… | Global and regional burden of measles an… | — | 홍역의 조용한 복귀 = 홍역 세계 질병부담·접종률, 같은 연구 |
| 2026-11-04-4 | 어긋남 | Scientists finally discover how a common… | Association of Bacteroides fragilis with… | 10.1038/s41586-026-10375-0 — A pro-carcinogenic bacterial toxin binds claudin-4 to cleave E-cadherin | 장내 세균이 대장암을 일으키는 기전 기사인데 붙은 논문은 1995년 소아 설사 역학 |
| 2026-11-05-4 | 맞음 | A death sentence for ‘sloppy’ cancers | Cancer-selective gene circuits via intri… | — | 리보솜 프레임시프트를 이용한 암 선택 유전자 회로 = "엉성한" 암에 사형선고, 같은 연구 |
| 2026-11-09-1 | 어긋남 | Daily briefing: See a tardigrade shed it… | Beneficial early, harmful later: age-dep… | (없음) | 완보동물 탈피 영상 브리핑인데 붙은 논문은 고환 인자와 수컷 사망률. 후보에 대체 논문 없음 |
| 2026-11-09-2 | 어긋남 | Rise of Germanic and Celtic languages is… | Language models transmit behavioural tra… | 10.1038/s41586-026-11198-9 — Tracing the spread of Celtic languages using ancient genomics (함께: 10.1038/s41586-025-09064-1 Germanic) | 고대 DNA와 게르만·켈트어 기사인데 붙은 논문은 언어모델의 숨은 신호 전달 |
| 2026-11-11-2 | 어긋남 | Mongolia’s iconic grasslands are in cris… | AMOC weakening unlikely to cool large pa… | (없음) | 몽골 초원과 균류 기사인데 붙은 논문은 대서양 자오선 순환(AMOC). 후보에도 해당 연구 없음 |
| 2026-11-12-3 | 의심 | When your gut bacteria run out of fiber,… | Digestion-resistant proteins support the… | (없음) | 장내 세균이 점막을 먹는다는 기사에 식이섬유·식물성 단백질 대사물 논문이 붙음 — 분야는 같으나 같은 연구로 보기 어려움 |
| 2026-11-12-5 | 어긋남 | DeepMind's ultra-powerful AI for genome … | Collateral mutagenesis funnels varied DN… | (없음) | DeepMind 유전체 매핑 AI 기사인데 붙은 논문은 DNA 손상 서명 SBS5. 후보에도 해당 연구 없음 |
| 2026-11-13-2 | 어긋남 | Who needs sex? Kelp reproduce asexually … | The oldest known elephant butchery event | 10.1371/journal.pbio.3004065 — Life-cycle plasticity enables conditional asexual reproduction in a kelp | 켈프 무성생식 기사인데 붙은 논문은 코끼리 도축 유적 |
| 2026-11-14-1 | 어긋남 | Even giant anteaters in remote Brazil ha… | Land-use change undermines the stability… | 10.1038/s41586-026-11285-x — Human land use drives microplastic abundance in terrestrial wildlife | 큰개미핥기 혈액 미세플라스틱 기사인데 붙은 논문은 조류 기능다양성 안정성 |
| 2026-11-14-2 | 맞음 | A revolutionary new microscope could rev… | Crossed laser phase plates for transmiss… | — | 교차 레이저 위상판 투과전자현미경 = 새 현미경, 같은 연구 |
| 2026-11-14-5 | 어긋남 | Too dry for cacti: extreme droughts coul… | Validation of clinical and preclinical o… | 10.1038/s41586-026-11265-1 — Severe drought and warming increase the extinction risk of cacti | 선인장 가뭄 멸종 기사인데 붙은 논문은 임상·전임상 비만 정의 검증 |
| 2026-11-15-3 | 어긋남 | Found: a protein that drives ageing with… | Bistable regulation of adipocyte heterog… | 10.1016/j.immuni.2026.10.013 — Granzyme K is a driver of age-related tissue remodeling and functional decline… | 염증 없이 노화를 이끄는 단백질(그랜자임 K) 기사인데 붙은 논문은 지방세포 열생성 |
| 2026-11-15-4 | 어긋남 | New culprit in early Alzheimer’s: blood–… | Rapid global growth and intensification … | 10.1016/j.cell.2026.10.039 — The blood-brain barrier imports diverse neuroprotective proteins through pathways impaired early in Alzheimer’s disease models | 혈액뇌장벽과 알츠하이머 기사인데 붙은 논문은 뎅기열 세계 부담 |
| 2026-11-17-2 | 어긋남 | Is the sixth great extinction imminent? … | The contribution of animal pollinators t… | (없음) | 여섯 번째 대멸종 논평인데 붙은 논문은 꽃가루 매개자의 작물 기여. 후보도 뉴스뿐이라 근거 논문 없음 |
| 2026-11-17-3 | 맞음 | Genetic variant that reshaped the human … | Effects of introgressed Neanderthal alle… | — | 네안데르탈 유래 변이와 뇌 형태 — 같은 연구 |
| 2026-11-18-3 | 어긋남 | Measles is back in the US: what worries … | Rapid global growth and intensification … | (없음) | 미국 홍역 기사인데 붙은 논문은 뎅기열 세계 부담. 후보도 뉴스뿐 |
| 2026-11-18-4 | 의심 | The world’s most precious brain samples … | Adolescent development accelerates respo… | (없음) | 사람 뇌 시료 연구 특집에 사람 신피질 뉴런 발달 프리프린트가 붙음 — 분야는 맞으나 특집의 단일 근거로 보기 어려움 |
| 2026-11-19-3 | 맞음 | Tropical land-use intensification reshap… | Tropical land-use intensification restru… | — | 열대 토지이용 집약화와 생물다양성 재편 — 같은 연구 |
| 2026-11-20-4 | 맞음 | What do various cancers have in common? | Conservation of the tumour microenvironm… | — | 여러 암의 공통점 = 장기·종을 넘는 종양미세환경 보존, 같은 연구 |
| 2026-11-24-2 | 맞음 | A butterfly that fooled scientists for 2… | Revisiting Colobura (Lepidoptera: Nympha… | — | 200년간 헷갈린 나비 = Colobura 신종 기재, 같은 연구 |
| 2026-11-25-1 | 어긋남 | Himalayan disasters demand biodiversity … | The contribution of animal pollinators t… | (없음) | 히말라야 재난·국경을 넘는 보전 서신인데 붙은 논문은 꽃가루 매개자의 작물 기여 |
| 2026-11-25-2 | 의심 | Why don't weight-loss drugs like Ozempic… | Longitudinal Analysis of Obesity Drug Us… | 10.1056/nejmoa2032183 — Once-Weekly Semaglutide in Adults with Overweight or Obesity (STEP 1) | 약효 차이를 다루는 해설인데 붙은 논문은 처방 추세·인식 조사 — 분야만 같음 |
| 2026-11-25-4 | 어긋남 | Watch out, AlphaFold: Claude and ChatGPT… | Collateral mutagenesis funnels varied DN… | (없음) | Claude·ChatGPT의 생물학 능력 기사인데 붙은 논문은 DNA 손상 서명 SBS5. 후보도 뉴스뿐 |
| 2026-11-29-4 | 맞음 | Life-saving cancer drug pumped out by a … | Complete biosynthesis and production of … | — | 식물에서 파클리탁셀 전합성·생산 — 같은 연구 |
| 2026-12-03-2 | 어긋남 | Popular artificial sweetener contains a … | Re‐evaluation of sucralose (E 955) as a … | 10.1080/10937404.2023.2213903 — Toxicological and pharmacokinetic properties of sucralose-6-acetate and its parent sucralose | DNA를 끊는 성분(수크랄로스-6-아세테이트) 기사인데 붙은 논문은 EFSA 식품첨가물 재평가 |
| 2026-12-03-5 | 의심 | A common vitamin could help fight fatty … | Niacin Derivatives in MASLD: Metabolic a… | (없음) | 나이아신·MASLD라는 주제는 맞지만 붙은 것이 리뷰 논문이어서 "뿌리부터 잡는다"는 새 발견과 대응하는지 불확실 |
| 2026-12-04-1 | 의심 | Popular brain-boosting supplement ingred… | Serum tyrosine increases all-cause morta… | 10.18632/aging.206326 — The role of phenylalanine and tyrosine in longevity: a cohort and Mendelian randomization study | 티로신·수명이라는 주제는 같으나 기사의 "남성에서" 초점이 어느 논문인지 가려지지 않음 |
| 2026-12-04-4 | 어긋남 | A drug to help keep common breast tumour… | Lipid kinase PI5P4Kγ suppresses dendriti… | 10.1056/nejmoa2608669 — Giredestrant in the Treatment of ER-Positive, HER2-Negative Early Breast Cancer | 유방암 재발 억제 약 기사인데 붙은 논문은 수지상세포 항암면역 지질인산화효소 |
| 2026-12-05-2 | 어긋남 | New drug burns fat even on a diet packed… | Closed and open structures of the eukary… | 10.1016/j.celrep.2026.117873 — Prohibitin controls MRS2-Mediated mitochondrial Mg2+ uptake to Shape bioenergetics (관련: 10.1016/j.celrep.2023.112155) | 지방을 태우는 약 기사인데 붙은 논문은 Mrs2 채널의 구조 논문뿐 |
| 2026-12-07-1 | 의심 | Popular brain-boosting supplement ingred… | Serum tyrosine increases all-cause morta… | 10.18632/aging.206326 — The role of phenylalanine and tyrosine in longevity: a cohort and Mendelian randomization study | 2026-12-04-1과 같은 기사·같은 문제 |
| 2026-12-07-4 | 맞음 | Cooperation and conflict below ground | Fungal–bacterial cooperation secures pla… | — | 질소 제한에서 균류·세균 협력이 식물 생장을 지킨다 — 같은 연구 |
| 2026-12-08-3 | 어긋남 | The oncologist who helped to develop a t… | Lipid kinase PI5P4Kγ suppresses dendriti… | 10.1056/nejmoa2605555 — Daraxonrasib or Chemotherapy in Previously Treated Metastatic Pancreatic Cancer | "난치" 췌장암 치료를 개발한 종양내과 의사 인물 기사인데 붙은 논문은 무관한 면역학 논문 |

조사일: 2026-12-11. 제목 확인은 `source_first.crossref_record()` 로만 했습니다.
