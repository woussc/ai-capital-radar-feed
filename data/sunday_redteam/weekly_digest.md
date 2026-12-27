# AI Capital Radar — Sunday rollup

Generated: 2026-12-27T18:11:18.083866+00:00
Window: last 7 days (from 2026-12-20T18:11:18.083866+00:00)
Deltas: 61 (duplicate hashes in window: 16)

## Deltas by radar / source / severity

- Radar: ai_biopharma 46, ai_cybersecurity 12, ai_energy_grid 2, ai_infrastructure 1
- Source: biorxiv_tier4_preprint 19, cisa_kev_p0_candidate 11, ferc_issuance_p0_candidate 2, pubmed_tier4_literature 27, sec_8k_item105_p0_candidate 1, tsmc_monthly_revenue_p0_candidate 1
- Severity: high 15, low 46

## Buy-zone proximity (30 priority tickers)

| Ticker | Status | Close | Target | Distance % | Radars |
|---|---|---|---|---|---|
| NVO | Above Target | 39.61 | 36.50 | +8.52 | ai_biopharma |
| HUBB | Above Target | 444.82 | 405.00 | +9.83 | ai_energy_grid |
| ETN | Above Target | 335.28 | 305.00 | +9.93 | ai_energy_grid, ai_infrastructure |
| TSM | Above Target | 348.11 | 315.00 | +10.51 | ai_infrastructure |
| KLAC | Above Target | 138.60 | 125.00 | +10.88 | ai_infrastructure |
| MSFT | Above Target | 466.63 | 415.00 | +12.44 | ai_cybersecurity, ai_infrastructure |
| VRT | Above Target | 185.55 | 165.00 | +12.45 | ai_infrastructure |
| VST | Above Target | 148.74 | 132.00 | +12.68 | ai_energy_grid |
| NVDA | Above Target | 141.83 | 125.00 | +13.46 | ai_infrastructure |
| ASML | Above Target | 1344.54 | 1180.00 | +13.94 | ai_infrastructure |
| CEG | Above Target | 280.65 | 245.00 | +14.55 | ai_energy_grid |
| DDOG | Above Target | 196.83 | 170.00 | +15.78 | ai_cybersecurity |
| GEV | Above Target | 813.74 | 700.00 | +16.25 | ai_energy_grid |
| CCJ | Above Target | 67.65 | 58.00 | +16.64 | ai_energy_grid |
| TMO | Above Target | 728.27 | 620.00 | +17.46 | ai_biopharma |
| AVGO | Above Target | 398.38 | 335.00 | +18.92 | ai_infrastructure |
| PWR | Above Target | 667.85 | 560.00 | +19.26 | ai_energy_grid |
| PANW | Above Target | 500.95 | 410.00 | +22.18 | ai_cybersecurity |
| TLN | Above Target | 439.32 | 355.00 | +23.75 | ai_energy_grid |
| RBRK | Above Target | 142.82 | 115.00 | +24.19 | ai_cybersecurity |
| OKTA | Above Target | 230.47 | 185.00 | +24.58 | ai_cybersecurity |
| NET | Above Target | 396.92 | 315.00 | +26.01 | ai_cybersecurity |
| FTNT | Above Target | 202.14 | 160.00 | +26.34 | ai_cybersecurity |
| CRWD | Above Target | 259.64 | 205.00 | +26.65 | ai_cybersecurity |
| ANET | Above Target | 234.54 | 185.00 | +26.78 | ai_infrastructure |
| GENB | Above Target | 12.20 | 9.00 | +35.56 | ai_biopharma |
| TWST | Above Target | 122.13 | 90.00 | +35.70 | ai_biopharma |
| TEM | Above Target | 66.57 | 48.00 | +38.69 | ai_biopharma |
| TXG | Above Target | 70.82 | 45.00 | +57.38 | ai_biopharma |
| IAM | Above Target | 21.75 | 11.00 | +97.73 | ai_biopharma |

## Feed health (latest snapshot per radar)

HTTP 429 count (latest snapshots): 0

- ai_biopharma: OK clinicaltrials, openfda, biorxiv, pubmed; failed none; 429 0
- ai_cybersecurity: OK cisa_kev, sec_8k_item105, mitre_stix, fedramp; failed none; 429 0
- ai_energy_grid: OK ferc_elibrary, nrc_smr, pjm_queue, ercot_queue; failed eia_860m (DEGRADED: EIA-860M xlsx download HTTP 200, 55956 bytes, not a workbook (bot wall); index release detection only, no EIA_API_KEY provisioned); 429 0
- ai_infrastructure: OK tsmc_revenue, taiwan_mof, gpu_prices, edgar_infra; failed none; 429 0

Unexpected failures beyond documented fallbacks (eia_860m DEGRADED, biorxiv partial): none

## Deltas in window

### [high] ai_cybersecurity CSCO — cisa_kev_p0_candidate — 2026-12-16

CVE-2026-131524 Cisco Secure Firewall Adaptive Security Appliance (ASA) Software and Secure Firewall Threat Defense (FTD) Software: Cisco Secure Firewall ASA Software and Secure Firewall FTD Software contain a heap-based buffer overflow vulnerability that could allow an unauthenticated, remote attacker to execute arbitrary code on an affected device. Due date: 2026-12-19

https://nvd.nist.gov/vuln/detail/CVE-2026-131524

### [high] ai_cybersecurity CSCO — cisa_kev_p0_candidate — 2026-12-09

CVE-2026-131530 Cisco Secure Email Gateway: Cisco AsyncOS Software for Cisco Secure Email Gateway contains an improper neutralization of directives in dynamically evaluated code vulnerability in the Anti-Spam engine's email-header parsing logic. An unauthenticated remote attacker can send a crafted email containing arbitrary code in certain SMTP headers, which may result in root-level command execution on the underlying operating system. Due date: 2026-12-12

https://nvd.nist.gov/vuln/detail/CVE-2026-131530

### [high] ai_cybersecurity FTNT — cisa_kev_p0_candidate — 2026-12-16

CVE-2026-142383 Fortinet FortiWeb: Fortinet FortiWeb contains a path traversal vulnerability in the GUI that may allow an unauthenticated remote attacker to bypass authentication and execute requests as an administrator. Due date: 2026-12-19

https://nvd.nist.gov/vuln/detail/CVE-2026-142383

### [high] ai_cybersecurity FTNT — cisa_kev_p0_candidate — 2026-12-10

CVE-2026-147577 Fortinet FortiAnalyzer and FortiManager: Fortinet FortiAnalyzer and FortiManager contain an improper authentication vulnerability that allows an unauthenticated attacker to execute administrative commands on the affected device via crafted HTTP or HTTPS requests. Due date: 2026-12-13

https://nvd.nist.gov/vuln/detail/CVE-2026-147577

### [high] ai_cybersecurity MSFT — cisa_kev_p0_candidate — 2026-12-16

CVE-2026-145705 Microsoft Windows: Microsoft Windows contains an out-of-bounds read vulnerability in HTTP.sys that allows an unauthenticated remote attacker to disclose sensitive memory by sending crafted HTTP requests. Due date: 2026-12-19

https://nvd.nist.gov/vuln/detail/CVE-2026-145705

### [high] ai_cybersecurity MSFT — cisa_kev_p0_candidate — 2026-12-10

CVE-2026-105519 Microsoft Windows: Microsoft Windows Internet Information Services (IIS) contains an improper resolution of path equivalence vulnerability that allows an unauthenticated attacker to execute code over a network. Successful exploitation requires an affected application to use ASP.NET Forms authentication and configuration-based access restrictions on a protected endpoint. Due date: 2026-12-13

https://nvd.nist.gov/vuln/detail/CVE-2026-105519

### [high] ai_cybersecurity MSFT — cisa_kev_p0_candidate — 2026-12-09

CVE-2026-142748 Microsoft .NET Framework: Microsoft .NET Framework contains a code injection vulnerability in the ASP.NET dynamic compilation pipeline that allows an unauthenticated attacker to execute arbitrary code via a specially crafted HTTP request path processed by an affected application. Due date: 2026-12-12

https://nvd.nist.gov/vuln/detail/CVE-2026-142748

### [high] ai_cybersecurity MSFT — cisa_kev_p0_candidate — 2026-12-07

CVE-2026-145693 Microsoft Exchange Server: Microsoft Exchange Server contains an improper neutralization of input during web page generation vulnerability in Outlook on the web. An unauthenticated attacker can send a specially crafted email that, when viewed by a user in OWA, can execute attacker-controlled script in the user's session, allowing the attacker to read or send mail as that user. Due date: 2026-12-10

https://nvd.nist.gov/vuln/detail/CVE-2026-145693

### [high] ai_cybersecurity MSFT — cisa_kev_p0_candidate — 2026-12-04

CVE-2026-139934 Microsoft Azure API Management (APIM): Microsoft Azure API Management contains an incorrect authorization vulnerability that allows an unauthenticated remote attacker to send specially crafted requests to affected APIM Classic instances and perform unauthorized administrative operations, including secrets-management operations. Due date: 2026-12-07

https://nvd.nist.gov/vuln/detail/CVE-2026-139934

### [high] ai_cybersecurity NOW — cisa_kev_p0_candidate — 2026-12-22

CVE-2026-138442 ServiceNow ServiceNow AI Platform: ServiceNow AI Platform contains a use of externally-controlled input to select classes or code (“unsafe reflection”) vulnerability that allows an unauthenticated remote attacker to bypass script sandbox restrictions and execute arbitrary code on an affected instance. Due date: 2026-12-25

https://nvd.nist.gov/vuln/detail/CVE-2026-138442

### [high] ai_cybersecurity PANW — cisa_kev_p0_candidate — 2026-12-10

CVE-2026-0342 Palo Alto Networks PAN-OS: Palo Alto Networks PAN-OS contains an improper verification of cryptographic signature vulnerability in SAML authentication that allows an unauthenticated attacker to cause a denial of service or cause the affected firewall to make unauthorized requests to internal services. Due date: 2026-12-24

https://nvd.nist.gov/vuln/detail/CVE-2026-0342

### [high] ai_energy_grid FERC_EL25_49 — ferc_issuance_p0_candidate — 2026-12-17

FERC Issuance 20261217-3080 in EL25-49 family (EL25-49-003, EL25-49-000, AD24-11-002, EL25-20-002, ER26-1479-001, ER26-1088-001, ER26-1088-002), filed 2026-12-17: Order on Rehearing, Clarification, and Compliance Filing re Constellation Energy Generation, LLC v. PJM Interconnection, L.L.C. et al. under EL25-49 et al. [Order/Opinion/Commission Order/Opinion]

https://elibrary.ferc.gov/eLibrary/search

### [high] ai_energy_grid FERC_EL27_21 — ferc_issuance_p0_candidate — 2026-12-03

FERC Issuance 20261203-3090 in EL27-21 family (EL27-21-000), filed 2026-12-03: Notice Establishing Comment Period re The Office of the Ohio Consumers’ Counsel, et al. v. PJM Interconnection, L.L.C. under EL27-21. [Notice/Formal Notice]

https://elibrary.ferc.gov/eLibrary/search

### [high] ai_infrastructure TSM — tsmc_monthly_revenue_p0_candidate — 2026-12-10

TSMC 2026-11 revenue NT$561.91 billion, MoM -4.3%, YoY +63.5% (SEC 6-K 0001046179-26-000870 filed 2026-12-10)

https://www.sec.gov/Archives/edgar/data/1046179/000104617926000870/tsm-revenue20261210.htm

### [high] ai_cybersecurity MSFT — sec_8k_item105_p0_candidate — 2024-01-19

Form 8-K filed 2024-01-19; Items: 1.05,7.01,9.01; 8-K

https://www.sec.gov/Archives/edgar/data/789019/000119312524011295/d708866d8k.htm

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-17

bioRxiv preprint: Protein language model enables metagenomic-scale reconstruction of viral structural evolution

https://www.biorxiv.org/content/10.64898/2026.12.16.774483

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-17

bioRxiv preprint: Interpretable Antimicrobial Peptide Activity Prediction for E. coli Using Contrastive Regression and Sparse Autoencoders

https://www.biorxiv.org/content/10.64898/2026.12.15.774244

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-18

bioRxiv preprint: TmBench: Assessing protein language models for predicting protein thermal stability

https://www.biorxiv.org/content/10.64898/2026.12.11.772873

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-18

bioRxiv preprint: Flock: A Negative-Enriched Protein-Protein Interaction Dataset

https://www.biorxiv.org/content/10.64898/2026.09.30.755672

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-20

bioRxiv preprint: Critical evaluation of foundation models for protein discovery

https://www.biorxiv.org/content/10.64898/2026.04.26.720921

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Trimming antigen space for T cell receptors through conditional peptide generation

https://www.biorxiv.org/content/10.64898/2026.12.07.771801

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Accelerating open-source biomolecular models with Claude

https://www.biorxiv.org/content/10.64898/2026.11.29.770035

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Constructed Negatives Shape the Evaluation of Sequence-Based Protein--Protein Interaction Models

https://www.biorxiv.org/content/10.64898/2026.10.08.757593

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Closed-end gene prediction generates antisense shadow candidates in the human gut microbiome protein catalog

https://www.biorxiv.org/content/10.64898/2026.12.18.775322

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Generative AI models imprint signatures on protein sequences

https://www.biorxiv.org/content/10.64898/2026.12.18.774794

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Data Leakage and Evaluation Bias in Protein Function Prediction with Protein Language Models

https://www.biorxiv.org/content/10.64898/2026.12.18.775253

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-22

bioRxiv preprint: Protein Language Models: Learning From Evolution, Designing Beyond It

https://www.biorxiv.org/content/10.64898/2026.09.23.753106

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-22

bioRxiv preprint: Pooling and layer choice in protein language models: a case study on homology

https://www.biorxiv.org/content/10.64898/2026.12.15.774151

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-22

bioRxiv preprint: Additive baselines furnish no evidence for epistasis learning by MULTI-evolve

https://www.biorxiv.org/content/10.64898/2026.04.23.719915

### [low] ai_biopharma SDGR — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: In Silico Profiling of Pollutant Interactions with Mitochondrial Proteins and a Graphene Oxide-Based Carbonaceous Surface Model

https://www.biorxiv.org/content/10.64898/2026.12.14.774087

### [low] ai_biopharma SDGR — biorxiv_tier4_preprint — 2026-12-23

bioRxiv preprint: SCOPE: A generative model for decoding cellular evolution from unpaired single-cell transcriptomic snapshots via Schrödinger Bridge

https://www.biorxiv.org/content/10.64898/2026.12.21.775627

### [low] ai_biopharma TXG — biorxiv_tier4_preprint — 2026-12-21

bioRxiv preprint: Transcriptomic and genomic evidence is consistent with a putative S-RNase-based gametophytic self-incompatibility system in Spondias tuberosa

https://www.biorxiv.org/content/10.64898/2026.12.15.774189

### [low] ai_biopharma AI_BIOPHARMA — biorxiv_tier4_preprint — 2026-12-17

bioRxiv preprint: Probata: benchmarking protein language models for protein retrieval using experimentally supported activities

https://www.biorxiv.org/content/10.64898/2026.12.16.774509

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2027-01-01

PubMed 43236285: Knowledge, Attitudes, and Practices of Health Professionals Regarding Venous Thromboembolism Prevention at the Adult University Teaching Hospitals in Lusaka, Zambia: A Cross-Sectional Study.

https://pubmed.ncbi.nlm.nih.gov/43236285/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43237437: Social Stigma Toward Patients With Vitiligo in Japan.

https://pubmed.ncbi.nlm.nih.gov/43237437/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43237193: Barriers and solutions to accelerated, inclusive recruitment for Parkinson's disease research studies.

https://pubmed.ncbi.nlm.nih.gov/43237193/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43158732: Simulation of Extremely Complex Prototropic and Ring-Chain Tautomeric Equilibria in Water.

https://pubmed.ncbi.nlm.nih.gov/43158732/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43146875: Fragment-Based Discovery of Potent, RNA-Competitive, and Orally Bioavailable DHX8 Inhibitors.

https://pubmed.ncbi.nlm.nih.gov/43146875/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43137369: Fragment-Based Development of High-Affinity Macrocyclic Inhibitors of the Keap1-Nrf2 Protein-Protein Interaction.

https://pubmed.ncbi.nlm.nih.gov/43137369/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-23

PubMed 43234994: "Aunt Minnie" Meets Artificial Intelligence in Pharmacovigilance.

https://pubmed.ncbi.nlm.nih.gov/43234994/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-23

PubMed 43234223: Efficacy and Safety of Weekly Basal Insulin Efsitora Alfa Compared With Once-Daily Basal Insulin in Participants With Type 2 Diabetes From the QWINT-1 to -4 Phase 3 Trials: Analysis by GLP-1 RA Use.

https://pubmed.ncbi.nlm.nih.gov/43234223/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-23

PubMed 43234190: Aligning the Allergy/Immunology Workforce to Address Disparities: Past, Present, and Future.

https://pubmed.ncbi.nlm.nih.gov/43234190/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-23

PubMed 43234075: Perceptions, barriers, and associated factors of COVID-19 vaccination among older French adults in 2025: results from a national survey.

https://pubmed.ncbi.nlm.nih.gov/43234075/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-22

PubMed 43237257: Proteinuria, Genotype, and Kidney Outcomes in Alport Syndrome.

https://pubmed.ncbi.nlm.nih.gov/43237257/

### [low] ai_biopharma AZN — biorxiv_tier4_preprint — 2026-12-17

bioRxiv preprint: Adapting protein language models to the candidate pool: Transductive learning for antibody developability under distribution shift

https://www.biorxiv.org/content/10.64898/2026.12.15.774388

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-25

PubMed 42830129: Assessing the sustainability of fed-batch and continuous process formats for monoclonal antibody manufacturing via bioprocess modeling.

https://pubmed.ncbi.nlm.nih.gov/42830129/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43239683: Safety and Immunogenicity of Bivalent Respiratory Syncytial Virus Vaccine (RSVpreF) in Older Adults With HIV.

https://pubmed.ncbi.nlm.nih.gov/43239683/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43239681: Real-world retrospective refill claims analysis of direct-acting oral anticoagulants in patients with atrial fibrillation undergoing colonoscopy.

https://pubmed.ncbi.nlm.nih.gov/43239681/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 42784525: Development of Inno8, an orally administered factor VIIIa-mimetic antibody fragment for treatment of hemophilia A.

https://pubmed.ncbi.nlm.nih.gov/42784525/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2027-02-02

PubMed 43138860: Metagenomic mining of bacteriophage endolysins identifies a broad-spectrum antimicrobial for dairy preservation.

https://pubmed.ncbi.nlm.nih.gov/43138860/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43241333: A whole body-scale Affibody-based platform for cell-selective in vivo gene therapy.

https://pubmed.ncbi.nlm.nih.gov/43241333/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43241271: Computational-experimental integration in small-molecule drug discovery: lessons, limitations, and promises from an industry perspective.

https://pubmed.ncbi.nlm.nih.gov/43241271/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43241114: Tumor and peripheral immune modulation by FAP-IL2v (simlukafusp alfa) in advanced solid tumors: pharmacodynamic and biomarker analyses from a first-in-human phase I study.

https://pubmed.ncbi.nlm.nih.gov/43241114/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240893: Home screening for the early detection of atrial fibrillation in elderly hypertensive patients with left atrial enlargement: the DEFINE-AF study.

https://pubmed.ncbi.nlm.nih.gov/43240893/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240793: [Which center-level factors are associated with ultrasound use before operative delivery? A secondary Analysis of the INSTRUMODA cohort].

https://pubmed.ncbi.nlm.nih.gov/43240793/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240688: Open-source statistical reporting templates for recruitment time and participant count predictions at the design stage of clinical trials.

https://pubmed.ncbi.nlm.nih.gov/43240688/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240670: Preservative loss in tubing during static holds: Cause analysis and recommendations for manufacture of 2-phenoxyethanol preservative-containing formulations.

https://pubmed.ncbi.nlm.nih.gov/43240670/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240641: Analysis of solid hydrolysate cell culture media by FT-IR spectroscopy and water activity: effects of water ingress.

https://pubmed.ncbi.nlm.nih.gov/43240641/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240165: Effects of semaglutide on cerebrospinal fluid immune-cell signatures and Alzheimer's disease biomarkers: results from a 12-week exploratory phase 3b multi-omics immunophenotyping study.

https://pubmed.ncbi.nlm.nih.gov/43240165/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240138: Cost-Effectiveness Analysis of Influenza Vaccination With a High-Dose Vaccine Versus an Adjuvanted Quadrivalent Vaccine in Older Adults in Spain.

https://pubmed.ncbi.nlm.nih.gov/43240138/

### [low] ai_biopharma AI_BIOPHARMA — pubmed_tier4_literature — 2026-12-24

PubMed 43240108: Electronic Structure and Spin Coherence Properties of the Negatively Charged Vacancy in Germanium.

https://pubmed.ncbi.nlm.nih.gov/43240108/
