import streamlit as st


def apply_styles():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');

        :root {
            --bg: #07130f;
            --panel: #0d1e17;
            --panel-2: #10271d;
            --line: rgba(177, 216, 190, 0.12);
            --text: #edf6ee;
            --muted: #8ea99a;
            --green: #8bd2a2;
            --green-2: #b5e6bf;
            --amber: #e2bd7b;
        }

        html, body, [class*="css"] {
            font-family: 'Manrope', sans-serif;
        }

        .stApp {
            background:
                radial-gradient(ellipse at 82% 0%, rgba(45, 105, 69, 0.17), transparent 32%),
                radial-gradient(ellipse at 8% 18%, rgba(28, 78, 55, 0.12), transparent 28%),
                var(--bg);
            color: var(--text);
        }

        [data-testid="stHeader"] {
            background: rgba(7, 19, 15, 0.88);
        }

        [data-testid="stSidebar"] {
            background: #091811;
            border-right: 1px solid var(--line);
        }

        [data-testid="stSidebar"] > div:first-child {
            padding-top: 1.3rem;
        }

        .block-container {
            max-width: 1500px;
            padding-top: 2.0rem;
            padding-bottom: 2.6rem;
        }

        h1, h2, h3, p, label {
            color: var(--text);
        }

        h1 {
            font-size: 2.15rem !important;
            line-height: 1.1 !important;
            letter-spacing: -0.055em;
            font-weight: 800 !important;
        }

        h2 {
            letter-spacing: -0.035em;
        }

        [data-testid="stSidebar"] .stRadio label {
            color: #b6cbbd !important;
            font-size: 0.92rem;
        }

        [data-testid="stSidebar"] .stRadio [data-testid="stMarkdownContainer"] p {
            font-size: 0.9rem;
        }

        [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
            color: #8ea99a !important;
        }

        [data-testid="stSidebar"] .stRadio > div {
            gap: 0.35rem;
        }

        [data-testid="stSidebar"] .stRadio label:has(input:checked) {
            color: #c9f0d1 !important;
        }

        [data-testid="stSidebar"] .stCheckbox label {
            color: #d7e7db !important;
        }

        .side-brand {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            padding: 0.15rem 0.1rem 0.65rem;
        }

        .brand-symbol {
            width: 42px;
            height: 42px;
            border: 1px solid rgba(139, 210, 162, 0.35);
            border-radius: 13px;
            display: grid;
            place-items: center;
            color: #b7eac4;
            background: linear-gradient(145deg, rgba(80, 154, 103, 0.28), rgba(21, 61, 39, 0.18));
            font-size: 1.45rem;
        }

        .brand-name {
            color: #edf6ee;
            font-size: 0.96rem;
            font-weight: 800;
            letter-spacing: 0.11em;
        }

        .brand-caption, .side-label, .card-eyebrow, .plant-overline, .output-label {
            font-family: 'DM Mono', monospace;
            letter-spacing: 0.11em;
            font-size: 0.62rem;
            color: #7f9f8a;
        }

        .side-divider {
            height: 1px;
            background: var(--line);
            margin: 1.2rem 0;
        }

        .side-label {
            margin: 0 0 0.55rem 0.1rem;
        }

        .hardware-state {
            margin-top: 0.25rem;
        }

        .tag-good, .tag-muted, .tag-warn {
            display: inline-block;
            border-radius: 100px;
            padding: 0.24rem 0.55rem;
            font-family: 'DM Mono', monospace;
            font-size: 0.57rem;
            letter-spacing: 0.05em;
        }

        .tag-good {
            color: #a8ddb7;
            background: rgba(44, 105, 61, 0.2);
            border: 1px solid rgba(139, 210, 162, 0.22);
        }

        .tag-muted {
            color: #a1b1a6;
            background: rgba(89, 111, 95, 0.14);
            border: 1px solid rgba(177, 216, 190, 0.12);
        }

        .tag-warn {
            color: #e0c38a;
            background: rgba(112, 82, 37, 0.16);
            border: 1px solid rgba(226, 189, 123, 0.2);
        }

        .sidebar-foot {
            display: flex;
            align-items: center;
            gap: 0.45rem;
            color: #b7cabe;
            font-size: 0.75rem;
        }

        .online-dot, .notice-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #8bd2a2;
            display: inline-block;
            box-shadow: 0 0 12px rgba(139, 210, 162, 0.48);
        }

        .preview-version {
            margin-left: auto;
            color: #688573;
            font-family: 'DM Mono', monospace;
            font-size: 0.65rem;
        }

        .sidebar-note {
            padding: 0.65rem 0 0 0.95rem;
            color: #6f8a79;
            font-size: 0.68rem;
            line-height: 1.6;
        }

        .page-heading {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 1rem;
            margin-bottom: 1.35rem;
        }

        .page-description {
            color: #91a99a;
            font-size: 0.92rem;
            margin-top: 0.55rem;
            max-width: 720px;
        }

        .page-badge {
            border: 1px solid rgba(139, 210, 162, 0.24);
            border-radius: 100px;
            padding: 0.42rem 0.7rem;
            color: #a8ddb7;
            background: rgba(37, 87, 54, 0.18);
            white-space: nowrap;
            font-family: 'DM Mono', monospace;
            font-size: 0.62rem;
            letter-spacing: 0.08em;
        }

        .notice {
            display: flex;
            gap: 0.75rem;
            align-items: flex-start;
            border: 1px solid var(--line);
            border-radius: 13px;
            padding: 0.95rem 1.05rem;
            margin: 0.4rem 0 1.45rem;
            background: rgba(20, 47, 32, 0.55);
        }

        .notice-amber {
            background: rgba(85, 65, 31, 0.17);
            border-color: rgba(226, 189, 123, 0.2);
        }

        .notice-amber .notice-dot {
            background: var(--amber);
            box-shadow: 0 0 12px rgba(226, 189, 123, 0.35);
        }

        .notice strong {
            font-size: 0.84rem;
            color: #d6f0dc;
        }

        .notice p {
            margin: 0.18rem 0 0;
            color: #9bb2a1;
            font-size: 0.78rem;
        }

        .section-kicker {
            color: #8eae98;
            font-family: 'DM Mono', monospace;
            font-size: 0.66rem;
            letter-spacing: 0.12em;
            margin: 0.4rem 0 0.8rem;
        }

        .section-kicker span {
            color: #607d6a;
        }

        .metric-card {
            min-height: 138px;
            border: 1px solid var(--line);
            border-radius: 15px;
            padding: 1rem 1.05rem;
            background: linear-gradient(145deg, rgba(17, 43, 29, 0.94), rgba(11, 29, 21, 0.96));
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.11);
        }

        .metric-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .metric-label {
            color: #8ca997;
            font-family: 'DM Mono', monospace;
            font-size: 0.62rem;
            letter-spacing: 0.1em;
        }

        .metric-icon {
            width: 28px;
            height: 28px;
            display: grid;
            place-items: center;
            border-radius: 9px;
            color: #a8ddb7;
            background: rgba(82, 149, 99, 0.14);
            font-size: 1rem;
        }

        .metric-value {
            font-weight: 800;
            letter-spacing: -0.045em;
            color: #eff8ef;
            font-size: 1.65rem;
            margin-top: 0.65rem;
            line-height: 1.15;
        }

        .metric-subtitle {
            color: #789383;
            font-size: 0.7rem;
            margin-top: 0.35rem;
        }

        .panel-heading {
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            gap: 1rem;
            margin: 1.05rem 0 0.65rem;
        }

        .panel-heading h3 {
            font-size: 1.05rem;
            letter-spacing: -0.025em;
            font-weight: 700;
            margin: 0;
        }

        .panel-heading p {
            color: #779282;
            font-size: 0.7rem;
            margin: 0.2rem 0 0;
        }

        .plant-card {
            display: flex;
            align-items: center;
            gap: 1rem;
            border: 1px solid var(--line);
            border-radius: 15px;
            padding: 1rem;
            background: linear-gradient(135deg, rgba(30, 75, 47, 0.38), rgba(13, 31, 22, 0.9));
        }

        .plant-art {
            width: 78px;
            height: 78px;
            display: grid;
            place-items: center;
            border-radius: 13px;
            background: radial-gradient(circle, rgba(122, 189, 132, 0.24), rgba(35, 81, 47, 0.12));
            font-size: 2.7rem;
        }

        .plant-overline {
            font-size: 0.57rem;
        }

        .plant-copy h3 {
            margin: 0.25rem 0 0.08rem;
            font-size: 1.05rem;
        }

        .plant-copy p {
            color: #8da997;
            font-size: 0.73rem;
            margin: 0;
        }

        .plant-pills {
            display: flex;
            gap: 0.35rem;
            flex-wrap: wrap;
            margin-top: 0.6rem;
        }

        .plant-pills span {
            border: 1px solid rgba(139, 210, 162, 0.16);
            color: #9bc7a6;
            border-radius: 100px;
            padding: 0.18rem 0.48rem;
            font-size: 0.58rem;
        }

        .profile-note, .control-card, .safety-card, .ai-output-card, .guide-card, .model-status-card {
            border: 1px solid var(--line);
            border-radius: 14px;
            background: rgba(12, 30, 21, 0.83);
            padding: 1rem 1.05rem;
            margin-top: 0.65rem;
        }

        .profile-note-title {
            color: #d7ebdb;
            font-size: 0.76rem;
            font-weight: 700;
        }

        .profile-note p, .control-card p, .model-status-card p {
            color: #8da595;
            font-size: 0.73rem;
            line-height: 1.6;
            margin: 0.35rem 0 0;
        }

        .status-list {
            border: 1px solid var(--line);
            background: rgba(12, 30, 21, 0.78);
            border-radius: 13px;
            padding: 0.35rem 0.85rem;
        }

        .status-list > div {
            display: flex;
            align-items: center;
            gap: 0.55rem;
            padding: 0.65rem 0;
            border-bottom: 1px solid rgba(177, 216, 190, 0.07);
            color: #a9c0b0;
            font-size: 0.7rem;
        }

        .status-list > div:last-child {
            border-bottom: none;
        }

        .status-list b {
            margin-left: auto;
            color: #769382;
            font-size: 0.63rem;
            font-weight: 500;
        }

        .status-check {
            color: #8bd2a2;
        }

        .status-pending {
            color: #b99c68;
        }

        .control-card {
            margin-top: 0;
        }

        .control-card-top, .model-status-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .control-card h3, .model-status-card h3 {
            margin: 0.3rem 0 0;
            font-size: 1rem;
        }

        .control-icon {
            width: 35px;
            height: 35px;
            border-radius: 11px;
            background: rgba(77, 139, 92, 0.16);
            display: grid;
            place-items: center;
            color: #a9dcb4;
        }

        .safety-card {
            margin-top: 0;
            padding: 1.15rem;
        }

        .safety-title {
            color: #dcece0;
            font-size: 0.82rem;
            font-weight: 700;
            margin-bottom: 0.8rem;
        }

        .safety-title span {
            color: #9dd9aa;
            margin-right: 0.35rem;
        }

        .safety-row, .check-line {
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            padding: 0.58rem 0;
            border-bottom: 1px solid rgba(177, 216, 190, 0.08);
            color: #8da595;
            font-size: 0.7rem;
        }

        .safety-row b, .check-line b {
            color: #c7ddcd;
            font-size: 0.68rem;
            font-weight: 600;
        }

        .safety-row .state-off {
            color: #d5b77d;
        }

        .safety-foot, .output-disclaimer {
            color: #718b7b;
            font-size: 0.65rem;
            line-height: 1.55;
            margin-top: 0.9rem;
        }

        .sensor-health {
            border: 1px solid var(--line);
            border-radius: 14px;
            background: rgba(12, 30, 21, 0.8);
            padding: 0.4rem 0.9rem;
        }

        .sensor-health-row {
            display: flex;
            align-items: center;
            gap: 0.65rem;
            padding: 0.78rem 0;
            border-bottom: 1px solid rgba(177, 216, 190, 0.08);
        }

        .sensor-health-row:last-child {
            border-bottom: none;
        }

        .sensor-icon {
            width: 31px;
            height: 31px;
            display: grid;
            place-items: center;
            border-radius: 9px;
            background: rgba(83, 145, 99, 0.14);
            color: #9cd4a8;
        }

        .sensor-info {
            display: flex;
            flex-direction: column;
            gap: 0.12rem;
        }

        .sensor-info b {
            color: #d4e6d8;
            font-size: 0.72rem;
        }

        .sensor-info span {
            color: #779182;
            font-size: 0.62rem;
        }

        .health-pill {
            margin-left: auto;
            border-radius: 100px;
            padding: 0.24rem 0.45rem;
            font-family: 'DM Mono', monospace;
            font-size: 0.55rem;
            letter-spacing: 0.06em;
        }

        .health-demo {
            color: #cbb583;
            border: 1px solid rgba(203, 181, 131, 0.2);
            background: rgba(107, 83, 42, 0.15);
        }

        .health-pending {
            color: #cbb583;
            border: 1px solid rgba(203, 181, 131, 0.2);
            background: rgba(107, 83, 42, 0.15);
        }

        .empty-state {
            border: 1px dashed rgba(177, 216, 190, 0.16);
            border-radius: 13px;
            margin-top: 0.8rem;
            padding: 1rem;
            text-align: center;
        }

        .empty-state-icon {
            color: #8ecb9c;
            font-size: 1.35rem;
        }

        .empty-state b {
            display: block;
            color: #cde1d1;
            font-size: 0.73rem;
            margin-top: 0.35rem;
        }

        .empty-state p {
            color: #789282;
            font-size: 0.65rem;
            line-height: 1.55;
            margin: 0.3rem 0 0;
        }

        .upload-placeholder {
            border: 1px dashed rgba(139, 210, 162, 0.28);
            border-radius: 15px;
            min-height: 250px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            background: rgba(17, 43, 29, 0.35);
            color: #bed8c4;
            gap: 0.35rem;
        }

        .upload-symbol {
            font-size: 2rem;
            color: #9bd9a8;
        }

        .upload-placeholder b {
            font-size: 0.82rem;
        }

        .upload-placeholder span {
            color: #789282;
            font-size: 0.65rem;
        }

        .ai-output-card {
            min-height: 250px;
        }

        .ai-output-card h3 {
            font-size: 0.95rem;
            margin: 0.45rem 0;
        }

        .ai-output-card p {
            color: #8da595;
            font-size: 0.72rem;
            line-height: 1.6;
        }

        .output-divider {
            height: 1px;
            background: var(--line);
            margin: 1rem 0;
        }

        .output-label {
            font-size: 0.57rem;
        }

        .guide-card {
            min-height: 165px;
            margin-top: 0;
            margin-bottom: 0.75rem;
        }

        .guide-icon {
            color: #a1d9ad;
            font-size: 1.1rem;
        }

        .guide-label {
            color: #789b83;
            font-family: 'DM Mono', monospace;
            font-size: 0.58rem;
            letter-spacing: 0.1em;
            margin-top: 0.55rem;
        }

        .guide-card h3 {
            font-size: 0.95rem;
            margin: 0.3rem 0;
        }

        .guide-card p {
            color: #8da595;
            font-size: 0.7rem;
            line-height: 1.6;
            margin: 0;
        }

        .model-status-card {
            padding: 1.25rem;
        }

        .model-stat-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 0.7rem;
            margin-top: 1.1rem;
        }

        .model-stat-grid > div {
            background: rgba(28, 59, 39, 0.34);
            border: 1px solid rgba(177, 216, 190, 0.08);
            border-radius: 10px;
            padding: 0.75rem;
        }

        .model-stat-grid span, .model-stat-grid b {
            display: block;
        }

        .model-stat-grid span {
            color: #789282;
            font-size: 0.62rem;
        }

        .model-stat-grid b {
            color: #cce2d1;
            font-size: 0.8rem;
            margin-top: 0.3rem;
        }

        .assistant-welcome {
            display: flex;
            align-items: center;
            gap: 0.8rem;
            padding: 1rem;
            border: 1px solid var(--line);
            border-radius: 13px;
            background: rgba(15, 38, 26, 0.75);
            margin-bottom: 0.8rem;
        }

        .assistant-avatar {
            width: 42px;
            height: 42px;
            display: grid;
            place-items: center;
            border-radius: 12px;
            color: #c5eccd;
            background: rgba(82, 149, 99, 0.2);
            font-size: 1.35rem;
        }

        .assistant-welcome b {
            color: #d7ebdb;
            font-size: 0.8rem;
        }

        .assistant-welcome p {
            color: #819989;
            font-size: 0.68rem;
            margin: 0.15rem 0 0;
        }

        .app-footer {
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            border-top: 1px solid var(--line);
            margin-top: 2.7rem;
            padding-top: 1rem;
            color: #647e6e;
            font-family: 'DM Mono', monospace;
            font-size: 0.58rem;
            letter-spacing: 0.06em;
        }

        .space-20 {
            height: 1.25rem;
        }

        .stButton > button {
            border-radius: 10px;
            border: 1px solid rgba(139, 210, 162, 0.24);
            background: #245b39;
            color: #eff9f0;
            font-weight: 700;
            min-height: 2.65rem;
        }

        .stButton > button:hover {
            border-color: rgba(157, 224, 171, 0.55);
            background: #2d7047;
            color: #fff;
        }

        .stButton > button:disabled {
            border-color: rgba(177, 216, 190, 0.09);
            background: rgba(95, 119, 101, 0.14);
            color: #668071;
        }

        .stSlider [data-testid="stTickBar"] {
            background: #6e9e7a;
        }

        .stTabs [data-baseweb="tab-list"] {
            gap: 0.35rem;
            border-bottom: 1px solid var(--line);
        }

        .stTabs [data-baseweb="tab"] {
            color: #8ca997;
            background: transparent;
            border-radius: 8px 8px 0 0;
        }

        .stTabs [aria-selected="true"] {
            color: #c4e9cd !important;
            border-bottom-color: #8bd2a2 !important;
        }

        .stDataFrame {
            border: 1px solid var(--line);
            border-radius: 12px;
            overflow: hidden;
        }

        [data-testid="stFileUploader"] {
            border: 1px solid var(--line);
            border-radius: 13px;
            padding: 0.3rem;
            background: rgba(14, 33, 23, 0.5);
        }

        [data-testid="stChatInput"] {
            border-color: rgba(139, 210, 162, 0.22);
        }

        @media (max-width: 800px) {
            .page-heading {
                flex-direction: column;
            }
            .app-footer {
                flex-direction: column;
                gap: 0.35rem;
            }
            .model-stat-grid {
                grid-template-columns: 1fr;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def header(title, description, badge="DEMO PREVIEW"):
    st.markdown(
        f"""
        <div class="page-heading">
            <div>
                <h1>{title}</h1>
                <div class="page-description">{description}</div>
            </div>
            <div class="page-badge">{badge}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_tag(label, state="good"):
    class_name = {
        "good": "tag-good",
        "muted": "tag-muted",
        "warn": "tag-warn",
    }.get(state, "tag-muted")
    return f'<span class="{class_name}">{label}</span>'


def metric_card(label, value, subtitle, icon, state="neutral"):
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-top">
                <div class="metric-label">{label}</div>
                <div class="metric-icon">{icon}</div>
            </div>
            <div class="metric-value">{value}</div>
            <div class="metric-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_heading(title, subtitle=""):
    st.markdown(
        f"""
        <div class="panel-heading">
            <div>
                <h3>{title}</h3>
                <p>{subtitle}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
