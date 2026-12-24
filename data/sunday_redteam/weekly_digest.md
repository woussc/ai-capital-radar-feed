# AI Capital Radar — Sunday rollup

Generated: 2026-12-24T03:57:22.538325+00:00
Window: last 7 days (from 2026-12-17T03:57:22.538325+00:00)
Deltas: 32 (duplicate hashes in window: 0)

## Deltas by radar / source / severity

- Radar: ai_biopharma 17, ai_cybersecurity 12, ai_energy_grid 2, ai_infrastructure 1
- Source: biorxiv_tier4_preprint 17, cisa_kev_p0_candidate 11, ferc_issuance_p0_candidate 2, sec_8k_item105_p0_candidate 1, tsmc_monthly_revenue_p0_candidate 1
- Severity: high 15, low 17

## Buy-zone proximity (30 priority tickers)

| Ticker | Status | Close | Target | Distance % | Radars |
|---|---|---|---|---|---|
| HUBB | Above Target | 432.31 | 405.00 | +6.74 | ai_energy_grid |
| NVO | Above Target | 39.28 | 36.50 | +7.62 | ai_biopharma |
| ETN | Above Target | 335.89 | 305.00 | +10.13 | ai_energy_grid, ai_infrastructure |
| VRT | Above Target | 181.71 | 165.00 | +10.13 | ai_infrastructure |
| MSFT | Above Target | 460.21 | 415.00 | +10.89 | ai_cybersecurity, ai_infrastructure |
| TSM | Above Target | 349.85 | 315.00 | +11.06 | ai_infrastructure |
| VST | Above Target | 148.22 | 132.00 | +12.29 | ai_energy_grid |
| KLAC | Above Target | 140.57 | 125.00 | +12.46 | ai_infrastructure |
| NVDA | Above Target | 140.81 | 125.00 | +12.65 | ai_infrastructure |
| GEV | Above Target | 799.20 | 700.00 | +14.17 | ai_energy_grid |
| CEG | Above Target | 279.81 | 245.00 | +14.21 | ai_energy_grid |
| DDOG | Above Target | 196.45 | 170.00 | +15.56 | ai_cybersecurity |
| ASML | Above Target | 1365.01 | 1180.00 | +15.68 | ai_infrastructure |
| TMO | Above Target | 719.78 | 620.00 | +16.09 | ai_biopharma |
| CCJ | Above Target | 67.70 | 58.00 | +16.72 | ai_energy_grid |
| PWR | Above Target | 664.85 | 560.00 | +18.72 | ai_energy_grid |
| TLN | Above Target | 421.49 | 355.00 | +18.73 | ai_energy_grid |
| AVGO | Above Target | 399.65 | 335.00 | +19.30 | ai_infrastructure |
| PANW | Above Target | 492.88 | 410.00 | +20.21 | ai_cybersecurity |
| RBRK | Above Target | 140.37 | 115.00 | +22.06 | ai_cybersecurity |
| OKTA | Above Target | 225.95 | 185.00 | +22.14 | ai_cybersecurity |
| ANET | Above Target | 226.30 | 185.00 | +22.32 | ai_infrastructure |
| NET | Above Target | 388.59 | 315.00 | +23.36 | ai_cybersecurity |
| CRWD | Above Target | 253.46 | 205.00 | +23.64 | ai_cybersecurity |
| FTNT | Above Target | 199.41 | 160.00 | +24.63 | ai_cybersecurity |
| GENB | Above Target | 12.25 | 9.00 | +36.11 | ai_biopharma |
| TWST | Above Target | 126.08 | 90.00 | +40.09 | ai_biopharma |
| TEM | Above Target | 68.27 | 48.00 | +42.23 | ai_biopharma |
| TXG | Above Target | 69.07 | 45.00 | +53.49 | ai_biopharma |
| IAM | Above Target | 20.35 | 11.00 | +85.00 | ai_biopharma |

## Feed health (latest snapshot per radar)

HTTP 429 count (latest snapshots): 0

- ai_biopharma: OK clinicaltrials, openfda, pubmed; failed biorxiv (bioinformatics: bioRxiv bioinformatics: HTTP 500); 429 0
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
