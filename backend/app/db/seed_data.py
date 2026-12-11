from datetime import date

COMPANIES = [
    {
        "ticker": "AAPL",
        "name": "Apple Inc.",
        "sector": "Consumer Technology & Services",
        "cik": "0000320193",
        "description": "Designs, manufactures, and markets smartphones, personal computers, tablets, wearables, and high-margin digital services.",
    },
    {
        "ticker": "MSFT",
        "name": "Microsoft Corporation",
        "sector": "Enterprise Cloud & AI Software",
        "cik": "0000789019",
        "description": "Develops enterprise cloud infrastructure (Azure), productivity software (Microsoft 365), developer platforms, and AI copilots.",
    },
    {
        "ticker": "NVDA",
        "name": "NVIDIA Corporation",
        "sector": "Accelerated Computing & Semiconductors",
        "cik": "0001045810",
        "description": "Designs data center GPUs, networking interconnects, and CUDA software powering generative AI training and inference.",
    },
]

# Quarterly GAAP-style financial dataset (in USD millions, except EPS in USD/share)
# Derived consistently so gross_margin_pct, operating_margin_pct, and free_cash_flow match exact formulas.
QUARTERLY_BASE = [
    # AAPL (FY24 Q1-Q4, FY25 Q1-Q4)
    ("AAPL", 2024, "Q1", date(2023, 12, 30), 119575, 54855, 40373, 33916, 7696, 39895, 2392, 2.18, "10-Q", "0000320193-24-000006"),
    ("AAPL", 2024, "Q2", date(2024, 3, 30), 90753, 42271, 27900, 23636, 7903, 22690, 1996, 1.53, "10-Q", "0000320193-24-000069"),
    ("AAPL", 2024, "Q3", date(2024, 6, 29), 85777, 39678, 25352, 21448, 8006, 28858, 2151, 1.40, "10-Q", "0000320193-24-000095"),
    ("AAPL", 2024, "Q4", date(2024, 9, 28), 94930, 43879, 29591, 24980, 7765, 26811, 2908, 1.64, "10-K", "0000320193-24-000123"),
    ("AAPL", 2025, "Q1", date(2024, 12, 28), 124300, 58275, 42832, 36330, 8268, 29935, 2940, 2.40, "10-Q", "0000320193-25-000008"),
    ("AAPL", 2025, "Q2", date(2025, 3, 29), 95359, 44867, 29589, 24780, 8550, 23952, 3071, 1.65, "10-Q", "0000320193-25-000057"),
    ("AAPL", 2025, "Q3", date(2025, 6, 28), 91820, 43430, 28110, 23510, 8720, 27140, 2890, 1.58, "10-Q", "0000320193-25-000092"),
    ("AAPL", 2025, "Q4", date(2025, 9, 27), 101450, 48190, 32640, 27420, 8890, 29480, 3120, 1.84, "10-K", "0000320193-25-000119"),

    # MSFT (FY24 Q1-Q4, FY25 Q1-Q4)
    ("MSFT", 2024, "Q1", date(2023, 9, 30), 56517, 40215, 26895, 22291, 6659, 30583, 9917, 2.99, "10-Q", "0000950170-23-057121"),
    ("MSFT", 2024, "Q2", date(2023, 12, 31), 62020, 42397, 27032, 21870, 7142, 18853, 9735, 2.93, "10-Q", "0000950170-24-008814"),
    ("MSFT", 2024, "Q3", date(2024, 3, 31), 61858, 43353, 27581, 21939, 7653, 31917, 10952, 2.94, "10-Q", "0000950170-24-048288"),
    ("MSFT", 2024, "Q4", date(2024, 6, 30), 64727, 45043, 27925, 22036, 8056, 37195, 13873, 2.95, "10-K", "0000950170-24-087843"),
    ("MSFT", 2025, "Q1", date(2024, 9, 30), 65585, 45486, 30552, 24667, 7544, 34180, 14923, 3.30, "10-Q", "0000950170-24-118967"),
    ("MSFT", 2025, "Q2", date(2024, 12, 31), 69632, 47833, 31653, 24108, 7917, 22291, 15804, 3.23, "10-Q", "0000950170-25-010491"),
    ("MSFT", 2025, "Q3", date(2025, 3, 31), 70066, 48155, 32000, 25824, 8198, 37044, 16745, 3.46, "10-Q", "0000950170-25-058912"),
    ("MSFT", 2025, "Q4", date(2025, 6, 30), 74210, 50890, 34120, 27310, 8450, 39820, 17910, 3.67, "10-K", "0000950170-25-091204"),

    # NVDA (FY24 Q1-Q4, FY25 Q1-Q4)
    ("NVDA", 2024, "Q1", date(2023, 4, 30), 7192, 4648, 2140, 2043, 1875, 2911, 248, 0.08, "10-Q", "0001045810-23-000093"),
    ("NVDA", 2024, "Q2", date(2023, 7, 30), 13507, 9462, 6800, 6188, 2040, 6348, 289, 0.25, "10-Q", "0001045810-23-000175"),
    ("NVDA", 2024, "Q3", date(2023, 10, 29), 18120, 13400, 10417, 9243, 2294, 7333, 278, 0.37, "10-Q", "0001045810-23-000221"),
    ("NVDA", 2024, "Q4", date(2024, 1, 28), 22103, 16791, 13615, 12285, 2465, 11499, 254, 0.49, "10-K", "0001045810-24-000029"),
    ("NVDA", 2025, "Q1", date(2024, 4, 28), 26044, 20406, 16909, 14881, 2720, 15345, 369, 0.60, "10-Q", "0001045810-24-000124"),
    ("NVDA", 2025, "Q2", date(2024, 7, 28), 30040, 22574, 18642, 16599, 3090, 14489, 977, 0.67, "10-Q", "0001045810-24-000264"),
    ("NVDA", 2025, "Q3", date(2024, 10, 27), 35082, 26156, 21869, 19309, 3390, 17627, 813, 0.78, "10-Q", "0001045810-24-000316"),
    ("NVDA", 2025, "Q4", date(2025, 1, 26), 39331, 28723, 24034, 22091, 3714, 16628, 1077, 0.89, "10-K", "0001045810-25-000021"),
]


def build_metric_rows() -> list[dict]:
    rows: list[dict] = []
    for (
        ticker,
        fy,
        fq,
        period_end,
        revenue,
        gross_profit,
        operating_income,
        net_income,
        rd_expense,
        ocf,
        capex,
        eps,
        source_filing,
        accession,
    ) in QUARTERLY_BASE:
        fcf = ocf - capex
        gross_margin = round((gross_profit / revenue) * 100, 2)
        op_margin = round((operating_income / revenue) * 100, 2)

        metric_map = [
            ("revenue", revenue, "USD_MILLIONS"),
            ("gross_profit", gross_profit, "USD_MILLIONS"),
            ("operating_income", operating_income, "USD_MILLIONS"),
            ("net_income", net_income, "USD_MILLIONS"),
            ("rd_expense", rd_expense, "USD_MILLIONS"),
            ("operating_cash_flow", ocf, "USD_MILLIONS"),
            ("capex", capex, "USD_MILLIONS"),
            ("free_cash_flow", fcf, "USD_MILLIONS"),
            ("gross_margin_pct", gross_margin, "PERCENT"),
            ("operating_margin_pct", op_margin, "PERCENT"),
            ("eps_diluted", eps, "USD_PER_SHARE"),
        ]
        for metric_name, val, unit in metric_map:
            rows.append(
                {
                    "ticker": ticker,
                    "fiscal_year": fy,
                    "fiscal_quarter": fq,
                    "period_end": period_end,
                    "metric_name": metric_name,
                    "value": val,
                    "unit": unit,
                    "source_filing": source_filing,
                    "accession_number": accession,
                }
            )
    return rows


FILINGS_WITH_CHUNKS = [
    {
        "ticker": "AAPL",
        "doc_type": "10-K",
        "fiscal_year": 2024,
        "fiscal_quarter": "Q4",
        "filing_date": date(2024, 11, 1),
        "accession_number": "0000320193-24-000123",
        "title": "Apple Inc. FY2024 Form 10-K Annual Report",
        "chunks": [
            {
                "section": "MD&A - Services & Margin Mix",
                "content": (
                    "Apple Services revenue reached an all-time quarterly record in Q4 FY2024, driven by App Store, "
                    "cloud storage, AppleCare, and advertising expansion. Because Services carry structurally higher "
                    "gross margins than hardware products, the increasing mix of recurring Services revenue lifted "
                    "consolidated gross margin above 46%, partially offsetting seasonal product promotions and foreign "
                    "exchange headwinds."
                ),
            },
            {
                "section": "Risk Factors - Greater China & Supply Chain",
                "content": (
                    "Greater China net sales experienced competitive pressure from domestic smartphone OEMs and "
                    "macroeconomic softness during FY2024. Although Apple continued diversifying final assembly into "
                    "India and Vietnam, a substantial concentration of flagship iPhone manufacturing and component "
                    "sourcing remains located in mainland China, exposing gross margins to tariff policy shifts and "
                    "geopolitical trade restrictions."
                ),
            },
            {
                "section": "Risk Factors - Regulatory & App Store",
                "content": (
                    "Regulatory scrutiny in the European Union under the Digital Markets Act (DMA) and ongoing antitrust "
                    "proceedings in the United States Department of Justice target App Store commission structures, "
                    "alternative app marketplaces, and default browser/payment restrictions. Compliance changes such as "
                    "reduced take rates or third-party billing links could materially reduce high-margin Services growth."
                ),
            },
        ],
    },
    {
        "ticker": "AAPL",
        "doc_type": "EARNINGS_CALL",
        "fiscal_year": 2025,
        "fiscal_quarter": "Q2",
        "filing_date": date(2025, 5, 1),
        "accession_number": "0000320193-25-000057-CALL",
        "title": "Apple Inc. Q2 FY2025 Earnings Call Transcript",
        "chunks": [
            {
                "section": "Management Commentary - Apple Intelligence & Silicon",
                "content": (
                    "CEO Tim Cook highlighted that Apple Intelligence adoption across iPhone 16 and M4 Mac lineups "
                    "drove stronger upgrade velocity in markets where localized AI features launched. Management "
                    "emphasized Apple's Private Cloud Compute architecture using custom Apple Silicon servers, keeping "
                    "capital expenditures disciplined relative to hyperscaler peers while leveraging hybrid on-device "
                    "inference."
                ),
            },
            {
                "section": "CFO Remarks - Capital Allocation & Tariffs",
                "content": (
                    "CFO Kevan Parekh noted that Apple maintained net-cash-neutral capital return discipline through "
                    "aggressive share repurchases and dividend increases. Management flagged near-term tariff cost "
                    "exposure on certain hardware configurations, mitigated through supply-chain routing from India "
                    "and Vietnam for U.S.-bound units."
                ),
            },
        ],
    },
    {
        "ticker": "AAPL",
        "doc_type": "10-K",
        "fiscal_year": 2025,
        "fiscal_quarter": "Q4",
        "filing_date": date(2025, 10, 31),
        "accession_number": "0000320193-25-000119",
        "title": "Apple Inc. FY2025 Form 10-K Annual Report",
        "chunks": [
            {
                "section": "MD&A - FY2025 Consolidated Performance",
                "content": (
                    "During FY2025, Apple expanded consolidated gross margin to 47.5% in Q4 FY2025 and operating margin "
                    "above 32%, supported by double-digit Services growth, favorable silicon cost curves on 3nm nodes, "
                    "and disciplined operating expense control even as R&D investment grew to support on-device foundation "
                    "models and custom modem silicon."
                ),
            },
            {
                "section": "MD&A - R&D & Custom Silicon Roadmap",
                "content": (
                    "Research and development expenses rose steadily through FY2025 as Apple accelerated internal "
                    "cellular modem deployment, next-generation Neural Engine architectures, and Siri/Apple Intelligence "
                    "orchestration layers designed to run inference locally without proportional cloud GPU costs."
                ),
            },
        ],
    },
    {
        "ticker": "MSFT",
        "doc_type": "10-K",
        "fiscal_year": 2024,
        "fiscal_quarter": "Q4",
        "filing_date": date(2024, 7, 30),
        "accession_number": "0000950170-24-087843",
        "title": "Microsoft Corporation FY2024 Form 10-K Annual Report",
        "chunks": [
            {
                "section": "MD&A - Intelligent Cloud & Azure AI",
                "content": (
                    "Intelligent Cloud revenue growth in FY2024 was led by Azure and other cloud services, with AI "
                    "services contributing an expanding share of Azure growth. Management reported that demand for "
                    "AI training and inference workloads exceeded available data center GPU and power capacity throughout "
                    "the second half of FY2024."
                ),
            },
            {
                "section": "Liquidity & Capital Expenditures - Cloud Infrastructure",
                "content": (
                    "Capital expenditures including finance leases surged in Q4 FY2024 to $13.87 billion in cash capex "
                    "as Microsoft accelerated long-lived investments in data center land, shells, cooling systems, and "
                    "NVIDIA GPU clusters to relieve Azure AI capacity bottlenecks and support Microsoft 365 Copilot."
                ),
            },
            {
                "section": "Risk Factors - AI Infrastructure Depreciation & Margins",
                "content": (
                    "Microsoft warned that scaling cloud AI infrastructure increases depreciation expense and energy "
                    "costs ahead of full workload monetization. Higher cloud infrastructure depreciation can compress "
                    "Intelligent Cloud gross margin percentages if AI utilization ramps slower than server amortization."
                ),
            },
        ],
    },
    {
        "ticker": "MSFT",
        "doc_type": "EARNINGS_CALL",
        "fiscal_year": 2025,
        "fiscal_quarter": "Q2",
        "filing_date": date(2025, 1, 29),
        "accession_number": "0000950170-25-010491-CALL",
        "title": "Microsoft Corporation Q2 FY2025 Earnings Call Transcript",
        "chunks": [
            {
                "section": "CEO & CFO Commentary - Azure Capacity Constraints",
                "content": (
                    "CFO Amy Hood explained that Q2 FY2025 Azure AI revenue grew strongly, while non-AI cloud migrations "
                    "experienced temporary execution friction as sales teams prioritized Copilot and AI workloads. "
                    "Management projected Azure AI capacity constraints would begin easing toward the end of FY2025 as "
                    "new data center regions came online."
                ),
            },
            {
                "section": "Capex Guidance - Long-Lived Assets vs Servers",
                "content": (
                    "Approximately half of Microsoft's FY2025 infrastructure spend targeted long-lived assets (15-to-30 "
                    "year data center shells and power interconnects), while the remainder funded CPUs and GPUs matched "
                    "to contracted enterprise backlog and OpenAI API demand."
                ),
            },
        ],
    },
    {
        "ticker": "MSFT",
        "doc_type": "10-K",
        "fiscal_year": 2025,
        "fiscal_quarter": "Q4",
        "filing_date": date(2025, 7, 29),
        "accession_number": "0000950170-25-091204",
        "title": "Microsoft Corporation FY2025 Form 10-K Annual Report",
        "chunks": [
            {
                "section": "MD&A - Operating Leverage & Copilot Adoption",
                "content": (
                    "In FY2025, Microsoft expanded consolidated operating margins to 46.0% in Q4 FY2025 despite record "
                    "capital expenditures approaching $18 billion per quarter. Operating leverage came from disciplined "
                    "headcount growth, Microsoft 365 E5/Copilot seat expansion, and high-margin Commercial Bookings."
                ),
            },
            {
                "section": "MD&A - Multi-Cloud & Custom Silicon",
                "content": (
                    "To diversify compute supply and lower inference cost per token, Microsoft deployed Maia AI "
                    "accelerators and Cobalt ARM CPUs alongside third-party GPU fleets, improving Azure inference "
                    "unit economics for enterprise Copilot customers."
                ),
            },
        ],
    },
    {
        "ticker": "NVDA",
        "doc_type": "10-K",
        "fiscal_year": 2024,
        "fiscal_quarter": "Q4",
        "filing_date": date(2024, 2, 21),
        "accession_number": "0001045810-24-000029",
        "title": "NVIDIA Corporation FY2024 Form 10-K Annual Report",
        "chunks": [
            {
                "section": "MD&A - Hopper Architecture & Data Center Surge",
                "content": (
                    "NVIDIA Data Center revenue expanded dramatically through FY2024 as cloud service providers, "
                    "consumer internet companies, and enterprise customers deployed Hopper H100 and InfiniBand "
                    "networking platforms for generative AI training and large language model inference. Gross margin "
                    "expanded from 64.6% in Q1 FY2024 to 76.0% in Q4 FY2024 due to Data Center product mix and "
                    "strong operating leverage."
                ),
            },
            {
                "section": "Risk Factors - Export Controls & Supply Concentration",
                "content": (
                    "U.S. government export licensing restrictions targeting China and certain Middle Eastern markets "
                    "curtailed shipments of high-performance A100, H100, and H800 accelerators. Additionally, NVIDIA "
                    "relies on TSMC CoWoS advanced packaging and HBM memory suppliers, creating potential supply "
                    "bottlenecks during architecture transitions."
                ),
            },
        ],
    },
    {
        "ticker": "NVDA",
        "doc_type": "EARNINGS_CALL",
        "fiscal_year": 2025,
        "fiscal_quarter": "Q3",
        "filing_date": date(2024, 11, 20),
        "accession_number": "0001045810-24-000316-CALL",
        "title": "NVIDIA Corporation Q3 FY2025 Earnings Call Transcript",
        "chunks": [
            {
                "section": "CEO Commentary - Blackwell Production Ramp",
                "content": (
                    "CEO Jensen Huang stated that Blackwell architecture production was in full swing with strong "
                    "demand exceeding supply for several quarters ahead. Management noted that initial Blackwell rack-scale "
                    "NVL72 systems carry higher manufacturing complexity and startup costs, temporarily moderating "
                    "gross margins from the mid-75% Hopper peak toward the low-70% range during the transition."
                ),
            },
            {
                "section": "CFO Remarks - Sovereign AI & Inference Scaling",
                "content": (
                    "CFO Colette Kress highlighted growing revenue diversification beyond U.S. hyperscalers into "
                    "sovereign AI clouds and enterprise inference workloads powered by NVIDIA NIM microservices and "
                    "CUDA software optimizations, while Spectrum-X Ethernet networking gained rapid adoption."
                ),
            },
        ],
    },
    {
        "ticker": "NVDA",
        "doc_type": "10-K",
        "fiscal_year": 2025,
        "fiscal_quarter": "Q4",
        "filing_date": date(2025, 2, 26),
        "accession_number": "0001045810-25-000021",
        "title": "NVIDIA Corporation FY2025 Form 10-K Annual Report",
        "chunks": [
            {
                "section": "MD&A - FY2025 Blackwell & Operating Margin Scale",
                "content": (
                    "In Q4 FY2025, NVIDIA generated $39.33 billion in revenue and $24.03 billion in operating income "
                    "(61.1% operating margin), reflecting rapid Blackwell GB200 NVL72 shipments alongside continued Hopper "
                    "demand. Gross margin settled at 73.0% as initial Blackwell ramp costs were balanced by Software "
                    "and Networking attach rates."
                ),
            },
            {
                "section": "MD&A - Free Cash Flow & Supply Commitments",
                "content": (
                    "NVIDIA converted strong net income into $16.63 billion of operating cash flow in Q4 FY2025 while "
                    "maintaining an asset-light fabless model with modest capex ($1.08 billion in Q4 FY2025) relative "
                    "to hyperscaler customers, using excess free cash flow for share repurchases and strategic supply "
                    "prepayments for HBM3e and CoWoS capacity."
                ),
            },
        ],
    },
]
