import os
import io
import json
import re
import zipfile
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
load_dotenv()

DADOS_DIR = Path("dados_cvm")
DADOS_DIR.mkdir(exist_ok=True)

CVM_COTAS_URL = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{yyyymm}.zip"
CVM_CAD_URL   = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/cad_fi.csv"
HEADERS       = {"User-Agent": "Mozilla/5.0"}
MONTHS_TO_TRY = ["202604", "202603", "202602"]

STATUS_COLORS = {
    "CRÍTICO":     "#c0392b",
    "PREOCUPANTE": "#e67e22",
    "ATENÇÃO":     "#d4a017",
}

# Paleta WHG
WHG_PRIMARY   = "#1B4D4A"
WHG_SECONDARY = "#2D6E6A"
WHG_BG        = "#F5F5F5"
WHG_TEXT      = "#1A1A1A"

# ---------------------------------------------------------------------------
# WHG light theme CSS
# ---------------------------------------------------------------------------
DARK_CSS = """
<style>
/* ── base ── */
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
    background-color: #F5F5F5 !important;
    color: #1A1A1A !important;
}
[data-testid="stSidebar"] {
    background-color: #FFFFFF !important;
    border-right: 1px solid #D9D9D9 !important;
}
[data-testid="stSidebar"] * { color: #1A1A1A !important; }
[data-testid="stSidebar"] h2 { color: #1B4D4A !important; font-weight: 700; }
[data-testid="stSidebar"] hr { border-color: #D9D9D9 !important; }

/* ── header ── */
.monitor-header {
    background: #1B4D4A;
    padding: 22px 30px 18px;
    border-radius: 8px;
    margin-bottom: 24px;
}
.monitor-header h1 { color: #FFFFFF; margin: 0; font-size: 1.7rem; font-weight: 700; }
.monitor-header p  { color: rgba(255,255,255,.75); margin: 5px 0 0; font-size: 0.83rem; }

/* ── metric cards ── */
.metric-card {
    background: #FFFFFF;
    border: 1px solid #E0E0E0;
    border-radius: 6px;
    padding: 18px 20px;
    text-align: center;
    box-shadow: 0 1px 4px rgba(0,0,0,.07);
}
.metric-card .value { font-size: 2rem; font-weight: 700; color: #1B4D4A; }
.metric-card .label { font-size: 0.75rem; color: #666; margin-top: 4px; text-transform: uppercase; letter-spacing: .06em; }
.card-total    { border-top: 3px solid #1B4D4A; }
.card-atencao  { border-top: 3px solid #d4a017; }
.card-preocu   { border-top: 3px solid #e67e22; }
.card-critico  { border-top: 3px solid #c0392b; }
.card-destaque { border-top: 3px solid #2D6E6A; }

/* ── status badge ── */
.badge {
    padding: 2px 10px;
    border-radius: 4px;
    font-size: 0.73rem;
    font-weight: 700;
    color: #fff;
    white-space: nowrap;
}

/* ── data table ── */
.fund-table { width: 100%; border-collapse: collapse; font-size: 0.82rem; background: #fff; }
.fund-table thead tr { background: #1B4D4A; color: #FFFFFF; text-transform: uppercase; font-size: 0.7rem; letter-spacing: .05em; }
.fund-table th { padding: 10px 12px; text-align: left; }
.fund-table td { padding: 9px 12px; border-bottom: 1px solid #ECECEC; color: #1A1A1A; }
.fund-table tbody tr:nth-child(even) { background: #F5F5F5; }
.fund-table tbody tr:hover { background: #EAF2F1; }
.row-critico  td { border-left: 3px solid #c0392b; }
.row-preocu   td { border-left: 3px solid #e67e22; }
.row-atencao  td { border-left: 3px solid #d4a017; }

/* ── AI card ── */
.ai-card {
    background: #FFFFFF;
    border: 1px solid #D0DFde;
    border-left: 4px solid #1B4D4A;
    border-radius: 6px;
    padding: 20px 24px;
    font-size: 0.88rem;
    line-height: 1.7;
    color: #1A1A1A;
    box-shadow: 0 1px 4px rgba(0,0,0,.06);
}
.ai-card h4 { color: #1B4D4A; margin: 0 0 12px; font-size: 1rem; }

/* ── section title ── */
.section-title {
    font-size: 0.78rem;
    font-weight: 700;
    color: #1B4D4A;
    text-transform: uppercase;
    letter-spacing: .09em;
    border-bottom: 2px solid #1B4D4A;
    padding-bottom: 5px;
    margin: 28px 0 16px;
}

/* ── buttons ── */
[data-testid="stDownloadButton"] button,
button[kind="primary"] {
    background: #1B4D4A !important;
    color: #fff !important;
    border: none !important;
    border-radius: 4px !important;
}
button[kind="primary"]:hover { background: #2D6E6A !important; }

/* ── misc ── */
hr { border-color: #D9D9D9 !important; }
[data-testid="stMetric"] { background: #fff; border-radius: 6px; padding: 10px;
    box-shadow: 0 1px 3px rgba(0,0,0,.06); }

/* ── chat assistant ── */
.chat-card {
    background: #FFFFFF;
    border: 1px solid #C8DEDD;
    border-left: 4px solid #1B4D4A;
    border-radius: 8px;
    padding: 22px 26px 18px;
    margin-bottom: 28px;
    box-shadow: 0 1px 6px rgba(27,77,74,.08);
}
.chat-card h3 { color: #1B4D4A; margin: 0 0 4px; font-size: 1.05rem; font-weight: 700; }
.chat-card .chat-sub { color: #666; font-size: 0.78rem; margin-bottom: 14px; }
.selected-fund-box {
    background: #EAF2F1;
    border: 1px solid #2D6E6A;
    border-radius: 6px;
    padding: 12px 16px;
    margin-bottom: 4px;
}
.selected-fund-box .sf-name { font-weight: 700; color: #1B4D4A; font-size: .9rem; }
.selected-fund-box .sf-cnpj { font-size: .78rem; color: #2D6E6A; font-family: monospace; }
.chat-answer {
    background: #FAFAFA;
    border-left: 3px solid #1B4D4A;
    border-radius: 4px;
    padding: 18px 22px;
    font-size: .87rem;
    line-height: 1.75;
    color: #1A1A1A;
    margin-top: 14px;
}
.cvm-badge {
    display: inline-block;
    background: #1B4D4A;
    color: #fff;
    font-size: .7rem;
    font-weight: 700;
    padding: 2px 10px;
    border-radius: 3px;
    letter-spacing: .05em;
    margin-right: 8px;
}
.analysis-meta {
    font-size: .75rem;
    color: #888;
    margin-bottom: 10px;
}
</style>
"""

# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _extract_csv_from_zip(zip_bytes: bytes, yyyymm: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not csv_names:
            raise ValueError(f"Nenhum CSV encontrado no zip de {yyyymm}.")
        return zf.read(csv_names[0])


@st.cache_data(show_spinner="Baixando cotas da CVM…")
def load_cotas() -> pd.DataFrame:
    frames, skipped = [], []

    for yyyymm in MONTHS_TO_TRY:
        local_csv = DADOS_DIR / f"inf_diario_fi_{yyyymm}.csv"

        if local_csv.exists():
            frames.append(pd.read_csv(local_csv, sep=";", dtype=str))
            continue                    # carrega TODOS os meses disponíveis

        url = CVM_COTAS_URL.format(yyyymm=yyyymm)
        try:
            resp = requests.get(url, timeout=120, headers=HEADERS)
            if resp.status_code in (403, 404):
                skipped.append((yyyymm, resp.status_code))
                continue
            resp.raise_for_status()
            csv_bytes = _extract_csv_from_zip(resp.content, yyyymm)
            local_csv.write_bytes(csv_bytes)
            frames.append(pd.read_csv(io.BytesIO(csv_bytes), sep=";", dtype=str))
        except (requests.RequestException, ValueError, zipfile.BadZipFile) as exc:
            skipped.append((yyyymm, str(exc)))

    if not frames:
        msgs = ", ".join(f"{m} ({c})" for m, c in skipped)
        raise RuntimeError(f"Não foi possível carregar nenhum mês. Tentativas: {msgs or MONTHS_TO_TRY}")

    if skipped:
        st.warning("Meses ignorados: " + ", ".join(f"{m} ({c})" for m, c in skipped))

    cotas = pd.concat(frames, ignore_index=True)
    cotas.columns = cotas.columns.str.strip().str.upper()

    if "CNPJ_FUNDO_CLASSE" not in cotas.columns and "CNPJ_FUNDO" in cotas.columns:
        cotas = cotas.rename(columns={"CNPJ_FUNDO": "CNPJ_FUNDO_CLASSE"})
    if "CNPJ_FUNDO_CLASSE" not in cotas.columns:
        raise RuntimeError(f"Coluna CNPJ não encontrada. Disponíveis: {list(cotas.columns)}")

    cotas["CNPJ_FUNDO_CLASSE"] = cotas["CNPJ_FUNDO_CLASSE"].str.strip()
    cotas["DT_COMPTC"]         = pd.to_datetime(cotas["DT_COMPTC"].str.strip(), errors="coerce")
    cotas["VL_QUOTA"]          = pd.to_numeric(cotas["VL_QUOTA"].str.replace(",", "."), errors="coerce")
    cotas["VL_PATRIM_LIQ"]     = pd.to_numeric(cotas.get("VL_PATRIM_LIQ", pd.Series(dtype=str)).str.replace(",", "."), errors="coerce")
    cotas = cotas.dropna(subset=["DT_COMPTC", "VL_QUOTA", "CNPJ_FUNDO_CLASSE"])
    return cotas.sort_values(["CNPJ_FUNDO_CLASSE", "DT_COMPTC"])


@st.cache_data(show_spinner="Baixando cadastro de fundos…")
def load_cadastro() -> pd.DataFrame:
    local = DADOS_DIR / "cad_fi.csv"
    if local.exists():
        raw = local.read_bytes()
    else:
        resp = requests.get(CVM_CAD_URL, timeout=120, headers=HEADERS)
        resp.raise_for_status()
        local.write_bytes(resp.content)
        raw = resp.content

    # cad_fi.csv pode ter CNPJ_FUNDO_CLASSE (Res. 175/2022) ou só CNPJ_FUNDO (formato antigo)
    wanted = {"CNPJ_FUNDO", "CNPJ_FUNDO_CLASSE", "DENOM_SOCIAL", "TP_FUNDO"}
    cad = pd.read_csv(
        io.BytesIO(raw), sep=";", encoding="latin-1", dtype=str,
        usecols=lambda c: c.strip().upper() in wanted,
    )
    cad.columns = cad.columns.str.strip().str.upper()

    # Garante que a chave de join sempre se chama CNPJ_FUNDO_CLASSE
    if "CNPJ_FUNDO_CLASSE" not in cad.columns and "CNPJ_FUNDO" in cad.columns:
        cad = cad.rename(columns={"CNPJ_FUNDO": "CNPJ_FUNDO_CLASSE"})

    for col in ("CNPJ_FUNDO_CLASSE", "DENOM_SOCIAL", "TP_FUNDO"):
        if col in cad.columns:
            cad[col] = cad[col].str.strip()
    return cad.drop_duplicates("CNPJ_FUNDO_CLASSE")


# ---------------------------------------------------------------------------
# Detection logic
# ---------------------------------------------------------------------------

def _extract_tipo(raw: str) -> str:
    r = str(raw).upper()
    if "IMOBIL" in r or "FII" in r:           return "FII"
    if "AÇÕES" in r or "FIA" in r:            return "FIA"
    if "DIREITO" in r or "FIDC" in r:         return "FIDC"
    if "COTAS" in r or "FIC" in r:            return "FIC"
    if "MULTIM" in r or "FIM" in r:           return "FIM"
    return "OUTROS"


def detect_repeated_cotas(cotas: pd.DataFrame, cutoff: date) -> pd.DataFrame:
    """
    Para cada fundo, mede o streak ATUAL: quantos dias consecutivos a cota
    permanece igual até o último dia disponível nos dados.

    Estratégia: percorre os valores de trás para frente a partir do último
    registro do fundo. Para quando a cota muda. Isso garante que fundos que
    se normalizaram em abril não apareçam como atrasados por conta de um
    pico antigo de março.

    O cutoff filtra apenas o início da janela de dados carregados — não limita
    streaks que cruzam a virada do mês, pois todo o DataFrame já está
    concatenado antes desta função ser chamada.
    """
    cutoff_ts = pd.Timestamp(cutoff)
    cotas_period = cotas[cotas["DT_COMPTC"] >= cutoff_ts]

    # Uma linha por (CNPJ, data): resolve duplicatas de ID_SUBCLASSE e
    # garante que cada fundo aparece exatamente UMA vez no resultado.
    cotas_period = (
        cotas_period
        .groupby(["CNPJ_FUNDO_CLASSE", "DT_COMPTC"], sort=True)["VL_QUOTA"]
        .first()
        .reset_index()
    )

    results = []
    for cnpj, grp in cotas_period.groupby("CNPJ_FUNDO_CLASSE"):
        grp = grp.sort_values("DT_COMPTC")
        if len(grp) < 2:
            continue

        quota_vals = grp["VL_QUOTA"].values
        dates      = grp["DT_COMPTC"].values

        # Conta quantos dias consecutivos, a partir do ÚLTIMO, têm a mesma cota
        last_quota   = quota_vals[-1]
        streak       = 0
        for i in range(len(quota_vals) - 2, -1, -1):
            if quota_vals[i] == last_quota:
                streak += 1
            else:
                break               # cota mudou → encerra contagem

        if streak >= 3:
            results.append({
                "CNPJ_FUNDO_CLASSE": cnpj,
                "DIAS_REPETIDOS":    streak,
                "ULTIMA_DATA":       pd.Timestamp(dates[-1]),
                "ULTIMA_COTA":       last_quota,
            })

    return pd.DataFrame(results)


def classify(days: int) -> str:
    if days >= 15: return "CRÍTICO"
    if days >= 6:  return "PREOCUPANTE"
    return "ATENÇÃO"


# ---------------------------------------------------------------------------
# Claude analysis
# ---------------------------------------------------------------------------

def chamar_claude(prompt: str, system_prompt: str = "") -> str:
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY não encontrada no arquivo `.env`.")
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 1024,
        "system": system_prompt,
        "messages": [{"role": "user", "content": prompt}],
    }
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers=headers,
        json=body,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["content"][0]["text"]


def analyze_with_claude(df_top: pd.DataFrame) -> str:
    table_text = df_top[["NOME", "CNPJ_FUNDO_CLASSE", "DIAS_REPETIDOS", "STATUS"]].to_string(index=False)
    system = "Você é um analista especialista em fundos de investimento brasileiros regulados pela CVM."
    prompt = f"""Abaixo estão os 3 fundos com maior número de dias consecutivos com cota repetida (sem atualização),
detectados a partir dos arquivos de informes diários disponibilizados pela CVM.

{table_text}

Forneça uma análise profissional em português abordando:
1. **Contexto regulatório**: O que a regulação CVM exige sobre atualização de cotas.
2. **Interpretação dos atrasos**: Possíveis causas técnicas, operacionais ou preocupantes.
3. **Avaliação de risco**: Nível de risco para os cotistas com base na distribuição dos atrasos.
4. **Fundos mais críticos**: Destaque os casos mais graves.
5. **Recomendações**: O que investidores e reguladores deveriam fazer.

Seja direto, técnico e baseie-se nos dados apresentados."""
    try:
        return chamar_claude(prompt, system)
    except Exception as exc:
        return f"Erro ao chamar a API do Claude: {exc}"


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------

def metric_card(value: str, label: str, css_class: str, color: str = "#e0e0e0") -> str:
    return f"""
    <div class="metric-card {css_class}">
        <div class="value" style="color:{color}">{value}</div>
        <div class="label">{label}</div>
    </div>"""


def status_badge(status: str) -> str:
    color = STATUS_COLORS.get(status, "#6b7280")
    return f'<span class="badge" style="background:{color}">{status}</span>'


def row_class(status: str) -> str:
    return {"CRÍTICO": "row-critico", "PREOCUPANTE": "row-preocu", "ATENÇÃO": "row-atencao"}.get(status, "")


def build_fund_table(df: pd.DataFrame) -> str:
    rows = []
    for _, r in df.iterrows():
        rc  = row_class(r["STATUS"])
        bdg = status_badge(r["STATUS"])
        rows.append(
            f'<tr class="{rc}">'
            f'<td>{r["NOME"]}</td>'
            f'<td style="font-family:monospace;font-size:.78rem">{r["CNPJ_FUNDO_CLASSE"]}</td>'
            f'<td style="text-align:center">{r["DIAS_REPETIDOS"]}</td>'
            f'<td>{r["ULTIMA_DATA"]}</td>'
            f'<td style="font-family:monospace">{r["ULTIMA_COTA"]}</td>'
            f'<td style="text-align:center">{bdg}</td>'
            f'</tr>'
        )
    header = (
        "<thead><tr>"
        "<th>Nome do Fundo</th><th>CNPJ</th>"
        "<th style='text-align:center'>Dias</th>"
        "<th>Última Data</th><th>Última Cota</th>"
        "<th style='text-align:center'>Status</th>"
        "</tr></thead>"
    )
    return f'<table class="fund-table">{header}<tbody>{"".join(rows)}</tbody></table>'


def to_excel(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Fundos Atrasados")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Chat assistant — Claude helpers
# ---------------------------------------------------------------------------

def search_funds_claude(query: str, funds_df: pd.DataFrame) -> list[dict]:
    """
    Etapa 1: pré-filtro local + Claude ranqueia os 5 mais relevantes em JSON.
    """
    q = query.strip().upper()
    mask = (
        funds_df["NOME"].str.upper().str.contains(q, na=False) |
        funds_df["CNPJ_FUNDO_CLASSE"].str.upper().str.contains(q, na=False)
    )
    candidates = funds_df[mask].head(60)

    if candidates.empty:
        fund_list    = funds_df[["NOME", "CNPJ_FUNDO_CLASSE"]].head(200).to_string(index=False)
        context_note = "Nenhum resultado exato foi encontrado. Tente identificar o fundo mais próximo semanticamente."
    else:
        fund_list    = candidates[["NOME", "CNPJ_FUNDO_CLASSE"]].to_string(index=False)
        context_note = ""

    prompt = f"""O usuário buscou: "{query}"
{context_note}

Lista de fundos disponíveis:
{fund_list}

Retorne APENAS um JSON válido (sem markdown, sem explicação) com os 5 fundos mais relevantes para a busca.
Formato exato:
[{{"nome": "NOME COMPLETO DO FUNDO", "cnpj": "XX.XXX.XXX/0001-XX"}}]

Se não houver nenhum fundo relevante, retorne: []"""

    try:
        raw = chamar_claude(prompt, "Você é um assistente de busca de fundos de investimento brasileiros.")
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())
    except Exception as exc:
        raise RuntimeError(f"Erro na busca Claude: {exc}")


def analyze_fund_claude(cnpj: str, nome: str, question: str,
                        atrasados: pd.DataFrame, cotas: pd.DataFrame,
                        cadastro: pd.DataFrame) -> str:
    """
    Etapa 2: monta contexto verificado (RAG simples) com dados reais dos
    últimos 60 dias e envia pro Claude com anti-alucinação explícita.
    """
    hoje = date.today()
    cutoff60 = pd.Timestamp(hoje - timedelta(days=60))

    # ── histórico 60 dias ─────────────────────────────────────────────────
    fund_hist = (
        cotas[
            (cotas["CNPJ_FUNDO_CLASSE"] == cnpj) &
            (cotas["DT_COMPTC"] >= cutoff60)
        ]
        .sort_values("DT_COMPTC")
        .drop_duplicates("DT_COMPTC")
        .copy()
    )

    if fund_hist.empty:
        return "Não há dados disponíveis para este fundo no período analisado."

    # ── estatísticas da cota ───────────────────────────────────────────────
    cotas_vals = fund_hist["VL_QUOTA"].dropna()
    cota_atual  = f"{cotas_vals.iloc[-1]:.6f}" if not cotas_vals.empty else "N/D"
    cota_min    = f"{cotas_vals.min():.6f}"     if not cotas_vals.empty else "N/D"
    cota_max    = f"{cotas_vals.max():.6f}"     if not cotas_vals.empty else "N/D"
    cota_media  = f"{cotas_vals.mean():.6f}"    if not cotas_vals.empty else "N/D"
    cota_std    = f"{cotas_vals.std():.6f}"     if len(cotas_vals) > 1 else "N/D"

    # Variação cota atual vs. 60 dias atrás
    if len(cotas_vals) >= 2:
        variacao = ((cotas_vals.iloc[-1] / cotas_vals.iloc[0]) - 1) * 100
        variacao_str = f"{variacao:+.4f}%"
    else:
        variacao_str = "N/D"

    # ── datas com repetição de cota ───────────────────────────────────────
    vals = fund_hist["VL_QUOTA"].values
    datas = fund_hist["DT_COMPTC"].values
    datas_repetidas = []
    for i in range(1, len(vals)):
        if vals[i] == vals[i - 1]:
            datas_repetidas.append(
                pd.Timestamp(datas[i]).strftime("%d/%m/%Y")
            )

    # ── PL e cotistas ─────────────────────────────────────────────────────
    pl_atual = "N/D"
    if "VL_PATRIM_LIQ" in fund_hist.columns:
        pl_series = fund_hist["VL_PATRIM_LIQ"].dropna()
        if not pl_series.empty:
            pl_val = pl_series.iloc[-1]
            pl_atual = f"R$ {pl_val:,.2f}" if pl_val < 1_000_000 else f"R$ {pl_val/1_000_000:.2f} M"

    cotistas = "N/D"
    if "NR_COTST" in fund_hist.columns:
        nr = fund_hist["NR_COTST"].dropna()
        if not nr.empty:
            cotistas = str(int(float(nr.iloc[-1])))

    # Captação e resgates (últimos 30 dias)
    cutoff30 = pd.Timestamp(hoje - timedelta(days=30))
    hist30 = fund_hist[fund_hist["DT_COMPTC"] >= cutoff30]
    captacao = resgates = "N/D"
    if "CAPTC_DIA" in hist30.columns:
        cap = pd.to_numeric(hist30["CAPTC_DIA"], errors="coerce").dropna()
        captacao = f"R$ {cap.sum():,.2f}" if not cap.empty else "N/D"
    if "RESG_DIA" in hist30.columns:
        res = pd.to_numeric(hist30["RESG_DIA"], errors="coerce").dropna()
        resgates = f"R$ {res.sum():,.2f}" if not res.empty else "N/D"

    # ── dados de atraso ────────────────────────────────────────────────────
    row = atrasados[atrasados["CNPJ_FUNDO_CLASSE"] == cnpj]
    if row.empty:
        dias, status = 0, "EM DIA"
        atraso_bloco = "Sem atraso de cota detectado no período analisado."
    else:
        r = row.iloc[0]
        dias   = int(r["DIAS_REPETIDOS"])
        status = r["STATUS"]
        atraso_bloco = (
            f"Dias consecutivos com cota repetida: {dias}\n"
            f"Status: {status}\n"
            f"Datas com repetição de cota: {', '.join(datas_repetidas) if datas_repetidas else 'nenhuma'}"
        )

    # ── tipo do fundo ──────────────────────────────────────────────────────
    tipo_fundo = "N/D"
    if not cadastro.empty:
        cad_row = cadastro[cadastro["CNPJ_FUNDO_CLASSE"] == cnpj]
        if not cad_row.empty and "TP_FUNDO" in cad_row.columns:
            tipo_fundo = str(cad_row.iloc[0]["TP_FUNDO"])

    # ── histórico formatado ────────────────────────────────────────────────
    hist_fmt = fund_hist[["DT_COMPTC", "VL_QUOTA", "VL_PATRIM_LIQ"]].copy()
    hist_fmt["DT_COMPTC"] = hist_fmt["DT_COMPTC"].dt.strftime("%d/%m/%Y")
    hist_text = hist_fmt.to_string(index=False)

    # ── monta contexto verificado (RAG) ────────────────────────────────────
    contexto = f"""=== CONTEXTO VERIFICADO — DADOS EXTRAÍDOS DIRETAMENTE DA CVM EM {hoje.strftime('%d/%m/%Y')} ===

IDENTIFICAÇÃO:
  Nome completo : {nome}
  CNPJ          : {cnpj}
  Tipo de fundo : {tipo_fundo}

SITUAÇÃO DE ATRASO:
  {atraso_bloco}

COTA (últimos 60 dias):
  Atual         : {cota_atual}
  Variação 60d  : {variacao_str}
  Mínima        : {cota_min}
  Máxima        : {cota_max}
  Média         : {cota_media}
  Desvio padrão : {cota_std}

PATRIMÔNIO E COTISTAS:
  PL atual      : {pl_atual}
  Cotistas      : {cotistas}
  Captação 30d  : {captacao}
  Resgates 30d  : {resgates}

HISTÓRICO COMPLETO DE COTAS (60 dias):
{hist_text}

=== FIM DO CONTEXTO VERIFICADO ==="""

    system_prompt = (
        "Você é analista sênior de fundos de investimento brasileiro. "
        "Responda APENAS com base nos dados fornecidos abaixo. "
        "NUNCA invente valores, datas ou informações. "
        "Se qualquer informação não estiver nos dados fornecidos, responda: "
        "'Não tenho dados suficientes para responder isso.' "
        "Sempre cite os dados específicos que embasam cada afirmação. "
        "Use português brasileiro. Seja direto e técnico."
    )

    pergunta_especifica = (
        f"\n\nPERGUNTA ESPECÍFICA DO ANALISTA: {question}"
        if question.strip()
        else "\n\nNenhuma pergunta específica — forneça análise completa."
    )

    user_prompt = f"""{contexto}

Com base EXCLUSIVAMENTE nos dados acima, forneça:

**1. OVERVIEW DO FUNDO**
Resumo dos principais dados: nome, tipo, PL, cotistas e situação atual.

**2. ANÁLISE DE RISCO**
Avalie os {dias} dias de atraso (status: {status}). Quais são os riscos para os cotistas?

**3. COMPORTAMENTO DA COTA (últimos 60 dias)**
Analise a variação, mínima, máxima e as datas de repetição identificadas.

**4. ALERTAS E PONTOS DE ATENÇÃO**
Liste objetivamente os pontos críticos observados nos dados.

**5. RECOMENDAÇÃO PARA O GESTOR**
Com base nos dados, qual ação é recomendada?
{pergunta_especifica}"""

    try:
        return chamar_claude(user_prompt, system_prompt)
    except Exception as exc:
        return f"Erro ao consultar Claude: {exc}"


# ---------------------------------------------------------------------------
# Chat assistant — UI component
# ---------------------------------------------------------------------------

def _is_cnpj(text: str) -> bool:
    """Detecta se o texto parece um CNPJ (contém / ou padrão numérico)."""
    clean = re.sub(r"[.\-/]", "", text.strip())
    return len(clean) == 14 and clean.isdigit()


def render_chat_assistant(atrasados: pd.DataFrame, cotas: pd.DataFrame,
                          cadastro: pd.DataFrame) -> None:
    """Renderiza o assistente de chat logo abaixo do header."""

    all_funds = cadastro[["CNPJ_FUNDO_CLASSE", "DENOM_SOCIAL"]].copy()
    all_funds = all_funds.rename(columns={"DENOM_SOCIAL": "NOME"})
    all_funds["NOME"] = all_funds["NOME"].fillna("[" + all_funds["CNPJ_FUNDO_CLASSE"] + "]")

    for key, default in [
        ("chat_stage", "search"),
        ("chat_results", []),
        ("chat_fund", None),
        ("chat_answer", ""),
        ("chat_answer_ts", ""),
    ]:
        if key not in st.session_state:
            st.session_state[key] = default

    st.markdown(
        '<div class="chat-card">'
        '<h3>🤖 Assistente de Fundos — Powered by Claude</h3>'
        '<div class="chat-sub">Busque pelo nome do fundo ou CNPJ e faça perguntas com base nos dados reais da CVM</div>',
        unsafe_allow_html=True,
    )

    # ── Etapa 1: busca ─────────────────────────────────────────────────────
    if st.session_state["chat_stage"] == "search":
        col_inp, col_btn = st.columns([5, 1])
        with col_inp:
            query = st.text_input(
                "busca_fundo",
                placeholder="Digite o nome do fundo ou CNPJ...",
                label_visibility="collapsed",
                key="chat_query_input",
            )
        with col_btn:
            buscar = st.button("🔍 Buscar Fundo", use_container_width=True, type="primary")

        if buscar and query.strip():
            q = query.strip().upper()
            # Pré-filtro local
            mask = (
                all_funds["NOME"].str.upper().str.contains(q, na=False) |
                all_funds["CNPJ_FUNDO_CLASSE"].str.upper().str.contains(q, na=False)
            )
            local_hits = all_funds[mask]

            # CNPJ exato com match único → pula direto para Etapa 2
            if _is_cnpj(query) and len(local_hits) == 1:
                row = local_hits.iloc[0]
                st.session_state["chat_fund"]   = {"nome": row["NOME"], "cnpj": row["CNPJ_FUNDO_CLASSE"]}
                st.session_state["chat_stage"]  = "question"
                st.session_state["chat_answer"] = ""
                st.rerun()

            # Busca via Claude para múltiplos/semânticos
            with st.spinner("Buscando fundos..."):
                try:
                    results = search_funds_claude(query, all_funds)
                    st.session_state["chat_results"] = results
                except RuntimeError as e:
                    st.error(str(e))

        results = st.session_state.get("chat_results", [])

        if results:
            st.markdown(
                '<div style="font-size:.8rem;color:#555;margin:12px 0 8px">'
                'Selecione o fundo para analisar:</div>',
                unsafe_allow_html=True,
            )
            cols = st.columns(min(len(results), 5))
            for i, fund in enumerate(results):
                with cols[i % len(cols)]:
                    nome_d = fund.get("nome", "—")[:38]
                    cnpj_d = fund.get("cnpj", "—")
                    if st.button(
                        f"{nome_d}\n{cnpj_d}",
                        key=f"chip_{i}",
                        use_container_width=True,
                    ):
                        st.session_state["chat_fund"]   = fund
                        st.session_state["chat_stage"]  = "question"
                        st.session_state["chat_answer"] = ""
                        st.rerun()
        elif st.session_state.get("chat_results") == [] and st.session_state.get("chat_query_input", "").strip():
            st.info("Nenhum fundo encontrado para essa busca. Tente outros termos ou um CNPJ completo.")

    # ── Etapa 2: pergunta lado a lado ──────────────────────────────────────
    elif st.session_state["chat_stage"] == "question":
        fund = st.session_state["chat_fund"]
        nome = fund.get("nome", "—")
        cnpj = fund.get("cnpj", "—")

        col_left, col_right = st.columns([1, 1], gap="large")

        with col_left:
            st.markdown(
                f'<div class="selected-fund-box">'
                f'<div class="sf-name">{nome}</div>'
                f'<div class="sf-cnpj">{cnpj}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.caption("Fundo selecionado — dados dos últimos 60 dias serão carregados automaticamente")

        with col_right:
            question = st.text_input(
                "Pergunta sobre o fundo",
                placeholder="Ex: Por que a cota está repetida? Qual o risco para cotistas?",
                key="chat_question_input",
            )
            col_a, col_b = st.columns([1, 1])
            with col_a:
                analisar = st.button("🤖 Analisar", use_container_width=True, type="primary")
            with col_b:
                if st.button("↩ Nova busca", use_container_width=True, key="chat_reset"):
                    st.session_state["chat_stage"]   = "search"
                    st.session_state["chat_results"] = []
                    st.session_state["chat_fund"]    = None
                    st.session_state["chat_answer"]  = ""
                    st.session_state["chat_answer_ts"] = ""
                    st.rerun()

        if analisar:
            with st.spinner("Analisando dados da CVM e consultando Claude..."):
                answer = analyze_fund_claude(cnpj, nome, question, atrasados, cotas, cadastro)
                st.session_state["chat_answer"]    = answer
                st.session_state["chat_answer_ts"] = date.today().strftime("%d/%m/%Y %H:%M")

        if st.session_state["chat_answer"]:
            ts  = st.session_state["chat_answer_ts"]
            txt = st.session_state["chat_answer"]

            st.markdown(
                f'<div class="analysis-meta">'
                f'<span class="cvm-badge">✓ Dados verificados CVM</span>'
                f'Análise gerada em {ts}'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.markdown(txt)

            st.download_button(
                label="📋 Exportar análise (.txt)",
                data=txt,
                file_name=f"analise_{cnpj.replace('/', '_')}_{date.today().strftime('%Y%m%d')}.txt",
                mime="text/plain",
                key="chat_export",
            )

    st.markdown("</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(
        page_title="Monitor de Fundos Atrasados – CVM",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(DARK_CSS, unsafe_allow_html=True)

    # ── load data ──────────────────────────────────────────────────────────
    try:
        cotas    = load_cotas()
        cadastro = load_cadastro()
    except RuntimeError as e:
        st.error(str(e))
        st.stop()

    total_fundos = len(cotas["CNPJ_FUNDO_CLASSE"].unique())

    # ── sidebar ────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## Filtros")
        st.markdown("---")

        periodo_dias = st.selectbox(
            "Período de análise",
            options=[30, 60, 90],
            format_func=lambda x: f"Últimos {x} dias",
            index=1,
        )
        cutoff = date.today() - timedelta(days=periodo_dias)

        st.markdown("---")

        criticidade_sel = st.multiselect(
            "Criticidade",
            options=["ATENÇÃO", "PREOCUPANTE", "CRÍTICO"],
            default=["ATENÇÃO", "PREOCUPANTE", "CRÍTICO"],
        )

        dias_min = st.slider("Dias mínimos de atraso", min_value=0, max_value=60, value=0)

        st.markdown("---")

        busca = st.text_input("Busca por nome ou CNPJ", placeholder="Ex: ITAÚ ou 00.017.024")

        st.markdown("---")

        st.markdown("**Filtro rápido por gestora**")
        gestora_whg = st.checkbox("WHG", value=False)
        gestora_custom = st.text_input(
            "Outra gestora",
            placeholder="Ex: KINEA, XP, BTG",
            help="Filtra fundos cujo nome contenha esse texto",
        )

        st.markdown("---")

        tipos_disponiveis = ["Todos", "FIA", "FIM", "FII", "FIC", "FIDC", "OUTROS"]
        tipo_sel = st.multiselect(
            "Tipo de fundo",
            options=tipos_disponiveis[1:],
            default=[],
            placeholder="Todos os tipos",
        )

        pl_min = st.slider("Patrimônio líquido mínimo (R$ M)", min_value=0, max_value=500, value=0, step=5)

        st.markdown("---")
        st.caption(f"Dados carregados: {total_fundos:,} fundos")
        st.caption(f"Período: {cutoff.strftime('%d/%m/%Y')} → hoje")

    # ── detect ─────────────────────────────────────────────────────────────
    with st.spinner("Detectando cotas repetidas…"):
        atrasados = detect_repeated_cotas(cotas, cutoff)

    if atrasados.empty:
        st.info("Nenhum fundo com cota repetida por 3+ dias no período selecionado.")
        return

    # ── enrich with cadastro ───────────────────────────────────────────────
    atrasados["STATUS"] = atrasados["DIAS_REPETIDOS"].apply(classify)
    atrasados = atrasados.merge(cadastro, on="CNPJ_FUNDO_CLASSE", how="left")
    # Usa DENOM_SOCIAL como nome; se ausente, exibe o CNPJ formatado como fallback
    sem_nome = atrasados["DENOM_SOCIAL"].isna() if "DENOM_SOCIAL" in atrasados.columns else pd.Series(True, index=atrasados.index)
    atrasados["NOME"] = atrasados.get("DENOM_SOCIAL", pd.Series(dtype=str))
    atrasados.loc[sem_nome, "NOME"] = "[" + atrasados.loc[sem_nome, "CNPJ_FUNDO_CLASSE"] + "]"

    if "TP_FUNDO" in atrasados.columns:
        atrasados["TIPO"] = atrasados["TP_FUNDO"].fillna("").apply(_extract_tipo)
    else:
        atrasados["TIPO"] = "N/D"

    # latest PL per fund
    pl_latest = (
        cotas[cotas["VL_PATRIM_LIQ"].notna()]
        .sort_values("DT_COMPTC")
        .groupby("CNPJ_FUNDO_CLASSE")["VL_PATRIM_LIQ"]
        .last()
        .reset_index()
    )
    atrasados = atrasados.merge(pl_latest, on="CNPJ_FUNDO_CLASSE", how="left")
    atrasados["PL_M"] = atrasados["VL_PATRIM_LIQ"] / 1_000_000

    atrasados = atrasados.sort_values("DIAS_REPETIDOS", ascending=False).reset_index(drop=True)

    # ── apply sidebar filters ──────────────────────────────────────────────
    filtrado = atrasados.copy()

    if criticidade_sel:
        filtrado = filtrado[filtrado["STATUS"].isin(criticidade_sel)]

    filtrado = filtrado[filtrado["DIAS_REPETIDOS"] >= dias_min]

    if busca.strip():
        q = busca.strip().upper()
        filtrado = filtrado[
            filtrado["NOME"].str.upper().str.contains(q, na=False) |
            filtrado["CNPJ_FUNDO_CLASSE"].str.upper().str.contains(q, na=False)
        ]

    # Filtros rápidos de gestora (acumulativos com busca geral)
    if gestora_whg:
        filtrado = filtrado[filtrado["NOME"].str.upper().str.contains("WHG", na=False)]
    if gestora_custom.strip():
        gc = gestora_custom.strip().upper()
        filtrado = filtrado[filtrado["NOME"].str.upper().str.contains(gc, na=False)]

    if tipo_sel:
        filtrado = filtrado[filtrado["TIPO"].isin(tipo_sel)]

    if pl_min > 0:
        filtrado = filtrado[filtrado["PL_M"].fillna(0) >= pl_min]

    # ── header ─────────────────────────────────────────────────────────────
    st.markdown(
        f"""
        <div class="monitor-header">
            <h1>📊 Monitor de Fundos com Cotas Atrasadas</h1>
            <p>Fonte: CVM · Informes Diários · Período: últimos {periodo_dias} dias
            · Atualizado em {date.today().strftime('%d/%m/%Y')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── chat assistant ─────────────────────────────────────────────────────
    render_chat_assistant(atrasados, cotas, cadastro)

    # ── summary cards ──────────────────────────────────────────────────────
    n_atencao     = (filtrado["STATUS"] == "ATENÇÃO").sum()
    n_preocupante = (filtrado["STATUS"] == "PREOCUPANTE").sum()
    n_critico     = (filtrado["STATUS"] == "CRÍTICO").sum()

    # "Fundos analisados" mostra o universo total quando não há filtro de
    # nome/gestora ativo. Quando um desses filtros está ativo, mostra apenas
    # os fundos que batem com o filtro (atrasados visíveis).
    any_name_filter = busca.strip() or gestora_whg or gestora_custom.strip()
    if any_name_filter:
        fundos_card  = len(filtrado["CNPJ_FUNDO_CLASSE"].unique())
        fundos_label = "Fundos filtrados"
    else:
        fundos_card  = total_fundos
        fundos_label = "Fundos analisados"

    mais_critico = filtrado.iloc[0] if not filtrado.empty else None

    c1, c2, c3, c4, c5 = st.columns(5)
    cards = [
        (c1, str(fundos_card),     fundos_label,             "card-total",   "#60a5fa"),
        (c2, str(n_atencao),       "Atenção (3–5 dias)",     "card-atencao", "#f1c40f"),
        (c3, str(n_preocupante),   "Preocupante (6–14 dias)","card-preocu",  "#e67e22"),
        (c4, str(n_critico),       "Crítico (15+ dias)",     "card-critico", "#e74c3c"),
        (c5,
         f"{mais_critico['DIAS_REPETIDOS']} dias" if mais_critico is not None else "—",
         f"Mais crítico: {mais_critico['NOME'][:28] + '…' if mais_critico is not None and len(mais_critico['NOME']) > 28 else (mais_critico['NOME'] if mais_critico is not None else '—')}",
         "card-destaque", "#a78bfa"),
    ]
    for col, val, lbl, css, color in cards:
        col.markdown(metric_card(val, lbl, css, color), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── charts ─────────────────────────────────────────────────────────────
    if filtrado.empty:
        st.warning("Nenhum fundo encontrado com os filtros aplicados.")
        return

    col_bar, col_pie = st.columns([3, 2])

    with col_bar:
        st.markdown('<div class="section-title">Top 20 — Dias de Atraso</div>', unsafe_allow_html=True)
        top20_chart = filtrado.head(20).copy()
        top20_chart["LABEL"] = top20_chart["NOME"].str[:35]
        top20_chart["COR"]   = top20_chart["STATUS"].map(STATUS_COLORS)

        bar = (
            alt.Chart(top20_chart)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                y=alt.Y("LABEL:N", sort="-x", title=None,
                        axis=alt.Axis(labelColor="#333333", labelFontSize=11)),
                x=alt.X("DIAS_REPETIDOS:Q", title="Dias Repetidos",
                        axis=alt.Axis(labelColor="#333333", gridColor="#E8E8E8")),
                color=alt.Color("COR:N", scale=None, legend=None),
                tooltip=[
                    alt.Tooltip("NOME:N",            title="Fundo"),
                    alt.Tooltip("CNPJ_FUNDO_CLASSE:N", title="CNPJ"),
                    alt.Tooltip("DIAS_REPETIDOS:Q",  title="Dias"),
                    alt.Tooltip("STATUS:N",           title="Status"),
                ],
            )
            .properties(height=420)
            .configure(background="#FFFFFF")
            .configure_view(strokeWidth=0, fill="#FFFFFF")
            .configure_axis(domainColor="#D9D9D9", tickColor="#D9D9D9", labelColor="#333333")
        )
        st.altair_chart(bar, use_container_width=True)

    with col_pie:
        st.markdown('<div class="section-title">Distribuição por Criticidade</div>', unsafe_allow_html=True)

        # Agrupa os atrasados filtrados por status e adiciona a fatia "EM DIA"
        pie_atrasados = (
            filtrado.groupby("STATUS")
            .size()
            .reset_index(name="Quantidade")
        )
        # "EM DIA" = universo do card − fundos atrasados visíveis
        n_em_dia_pizza = fundos_card - (n_atencao + n_preocupante + n_critico)
        pie_em_dia = pd.DataFrame([{"STATUS": "EM DIA", "Quantidade": max(0, n_em_dia_pizza)}])
        pie_data = pd.concat([pie_em_dia, pie_atrasados], ignore_index=True)

        all_colors = {"EM DIA": "#22c55e", **STATUS_COLORS}
        pie_data["COR"] = pie_data["STATUS"].map(all_colors)

        pie = (
            alt.Chart(pie_data)
            .mark_arc(innerRadius=55, outerRadius=130, cornerRadius=4)
            .encode(
                theta=alt.Theta("Quantidade:Q"),
                color=alt.Color("COR:N", scale=None, legend=None),
                tooltip=[
                    alt.Tooltip("STATUS:N",     title="Status"),
                    alt.Tooltip("Quantidade:Q", title="Fundos"),
                ],
            )
            .properties(height=280)
            .configure(background="#0e1117")
            .configure_view(strokeWidth=0, fill="#0e1117")
        )
        st.altair_chart(pie, use_container_width=True)

        # Legenda manual na ordem: EM DIA → ATENÇÃO → PREOCUPANTE → CRÍTICO
        for status, color in all_colors.items():
            cnt = pie_data.loc[pie_data["STATUS"] == status, "Quantidade"].sum()
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:8px;margin:4px 0">'
                f'<div style="width:12px;height:12px;border-radius:50%;background:{color}"></div>'
                f'<span style="color:#c9d1d9;font-size:.82rem">{status}: <b>{cnt}</b></span>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # ── table ──────────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">Fundos com Cotas Repetidas</div>', unsafe_allow_html=True)

    col_exp, col_btn = st.columns([6, 1])
    with col_exp:
        st.caption(f"{len(filtrado)} fundos exibidos após filtros")
    with col_btn:
        export_df = filtrado[["NOME", "CNPJ_FUNDO_CLASSE", "TIPO", "DIAS_REPETIDOS",
                               "ULTIMA_DATA", "ULTIMA_COTA", "PL_M", "STATUS"]].copy()
        export_df["ULTIMA_DATA"] = export_df["ULTIMA_DATA"].dt.strftime("%d/%m/%Y")
        export_df = export_df.rename(columns={
            "NOME": "Nome", "CNPJ_FUNDO_CLASSE": "CNPJ", "TIPO": "Tipo",
            "DIAS_REPETIDOS": "Dias Repetidos", "ULTIMA_DATA": "Última Data",
            "ULTIMA_COTA": "Última Cota", "PL_M": "PL (R$ M)", "STATUS": "Status",
        })
        st.download_button(
            label="⬇ Excel",
            data=to_excel(export_df),
            file_name=f"fundos_atrasados_{date.today().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    display = filtrado[["NOME", "CNPJ_FUNDO_CLASSE", "DIAS_REPETIDOS",
                         "ULTIMA_DATA", "ULTIMA_COTA", "STATUS"]].copy()
    display["ULTIMA_DATA"] = display["ULTIMA_DATA"].dt.strftime("%d/%m/%Y")
    display["ULTIMA_COTA"] = display["ULTIMA_COTA"].map(lambda x: f"{x:.6f}")

    st.markdown(build_fund_table(display), unsafe_allow_html=True)

    # ── Claude AI ──────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">Análise por Inteligência Artificial</div>', unsafe_allow_html=True)

    if st.button("Analisar top 3 com Claude", type="primary"):
        with st.spinner("Consultando Claude…"):
            st.session_state["claude_analysis"] = analyze_with_claude(filtrado.head(3))

    if "claude_analysis" in st.session_state:
        analysis_html = (
            st.session_state["claude_analysis"]
            .replace("**", "<b>", 1)  # open bold
        )
        analysis_html = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>",
                                st.session_state["claude_analysis"])
        analysis_html = analysis_html.replace("\n", "<br>")

        st.markdown(
            f'<div class="ai-card"><h4>Análise Claude</h4>{analysis_html}</div>',
            unsafe_allow_html=True,
        )

    # ── footer ─────────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        '<hr><p style="color:#4b5563;font-size:.75rem;text-align:center">'
        'Dados: CVM — dados.cvm.gov.br · '
        f'Período analisado: {cutoff.strftime("%d/%m/%Y")} → {date.today().strftime("%d/%m/%Y")}'
        '</p>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
