import streamlit as st
import pandas as pd
import requests
from openai import OpenAI
from datetime import datetime, timedelta
import time
import random

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="REINCIDENCIA-NATOR FINAL",
    layout="wide",
    page_icon="💎",
    initial_sidebar_state="expanded"
)

# ==============================================================================
# --- ESTILIZAÇÃO CSS (VISUAL PRO) ---
# ==============================================================================
st.markdown("""
<style>
    /* Fundo e Fontes */
    .stApp { background-color: #0E1117; font-family: 'Segoe UI', sans-serif; }
    
    /* Abas */
    .stTabs [data-baseweb="tab-list"] { gap: 8px; border-bottom: 1px solid #262730; }
    .stTabs [data-baseweb="tab"] { height: 50px; color: #A0A0A0; border: none; font-weight: 500; }
    .stTabs [data-baseweb="tab"]:hover { color: #FFFFFF; background-color: rgba(255, 255, 255, 0.05); }
    .stTabs [data-baseweb="tab"][aria-selected="true"] { background-color: rgba(75, 75, 255, 0.1); color: #FFFFFF; border-bottom: 3px solid #4B4BFF; font-weight: bold; }
    
    /* Cards KPI */
    .kpi-card { background-color: #262730; border-radius: 10px; padding: 20px; margin-bottom: 10px; border-left: 5px solid #4B4BFF; box-shadow: 0 4px 6px rgba(0,0,0,0.3); transition: transform 0.2s; }
    .kpi-card:hover { transform: translateY(-5px); }
    .kpi-title { font-size: 14px; color: #A0A0A0; text-transform: uppercase; margin-bottom: 5px; }
    .kpi-value { font-size: 32px; font-weight: 700; color: #FFFFFF; margin: 0; }
    .kpi-delta { font-size: 14px; margin-top: 5px; font-weight: 500; }
    
    /* Cores */
    .border-red { border-left-color: #FF4B4B !important; }
    .border-green { border-left-color: #00CC96 !important; }
    .border-yellow { border-left-color: #FFAA00 !important; }
    .text-red { color: #FF4B4B; }
    .text-green { color: #00CC96; }
    
    /* Botões */
    div.stButton > button { background: linear-gradient(90deg, #4B4BFF 0%, #0066CC 100%); color: white; border: none; padding: 10px 24px; border-radius: 8px; font-weight: 600; width: 100%; transition: 0.3s; }
    div.stButton > button:hover { box-shadow: 0 4px 12px rgba(75, 75, 255, 0.4); }
    
    /* Links */
    a { text-decoration: none; font-weight: bold; color: #4B4BFF !important; }
    a:hover { text-decoration: underline; color: #66b3ff !important; }
</style>
""", unsafe_allow_html=True)

def ui_card(title, value, delta=None, color="blue"):
    border_class = f"border-{color}" if color in ["red", "green", "yellow"] else ""
    delta_html = f"<div class='kpi-delta {'text-red' if 'Crítico' in str(delta) or '-' in str(delta) else 'text-green'}'>{delta}</div>" if delta else ""
    st.markdown(f"<div class='kpi-card {border_class}'><div class='kpi-title'>{title}</div><div class='kpi-value'>{value}</div>{delta_html}</div>", unsafe_allow_html=True)

# ==============================================================================
# --- LÓGICA DE NEGÓCIO ---
# ==============================================================================

API_URL = "https://ateltelecom.matrixdobrasil.ai"
COD_CONTA = "1"
LOGIN_USER = "Deifeson"
SENHA_CHAVE = "vUqByWn1CjE#GRvmj"
MODELO_GPT = "gpt-4o-mini"
OPENAI_API_KEY_DEFAULT = "" 

CANAIS_PERMITIDOS = ['CHAT', 'APPCHAT', 'BOTMESSENGER', 'INSTAGRAM', 'WHATSAPP']
SETORES_DEFINICAO = {
    'CANCELAMENTO': ['BARBOSA', 'ELOISA', 'LARISSA', 'EDUARDO', 'CAMILA', 'SAMARA'],
    'NEGOCIACAO': ['CARLA', 'LENK', 'ANA LUIZA', 'JULIETTI', 'RODRIGO', 'MONALISA', 'RAMOM', 'EDNAEL', 'LETICIA', 'RITA', 'MARIANA', 'FLAVIA S', 'URI', 'CLARA', 'WANDERSON', 'APARECIDA', 'CRISTINA', 'CAIO', 'LUKAS'],
    'SUPORTE': ['VALERIO', 'TARCISIO', 'GRANJA', 'ALICE', 'FERNANDO', 'SANTOS', 'RENAN', 'FERREIRA', 'HUEMILLY', 'LOPES', 'LAUDEMILSON', 'RAYANE', 'LAYS', 'JORGE', 'LIGIA', 'ALESSANDRO', 'GEIBSON', 'ROBERTO', 'OLIVEIRA', 'MAURÍCIO', 'AVOLO', 'CLEBER', 'ROMERIO', 'JUNIOR', 'ISABELA', 'WAGNER', 'CLAUDIA', 'ANTONIO', 'JOSE', 'LEONARDO', 'KLEBSON', 'OZENAIDE'],
    'NRC': ['RILDYVAN', 'MILENA', 'ALVES', 'MONICKE', 'AYLA', 'MARIANY', 'EDUARDA', 'MENEZES', 'JUCIENNY', 'MARIA', 'ANDREZA', 'LUZILENE', 'IGO', 'AIDA', 'CARIBÉ', 'MICHELLY', 'ADRIA', 'ERICA', 'HENRIQUE', 'SHYRLEI', 'ANNA', 'JULIA', 'FERNANDES']
}

@st.cache_data(ttl=7200)
def get_token():
    try:
        response = requests.post(f"{API_URL}/rest/v2/authuser", json={"login": LOGIN_USER, "chave": SENHA_CHAVE})
        return response.json().get('result', {}).get('token')
    except: return None

# --- CARGA PAGINADA (ENTERPRISE) ---
@st.cache_data(ttl=3600, show_spinner=False)
def get_data_matrix_paginated(start_date, end_date):
    token = get_token()
    if not token: return pd.DataFrame()
    
    url = f"{API_URL}/rest/v2/relAtAnalitico"
    dt_inicio = f"{start_date} 00:00:00"
    dt_fim = f"{end_date} 23:59:59"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    
    all_rows = []
    page = 1
    limit = 2000 
    MAX_PAGES = 50 # Limite de segurança (100k registros)
    
    status_text = st.empty()
    progress_bar = st.progress(0)
    
    try:
        while page <= MAX_PAGES:
            params = {"data_inicial": dt_inicio, "data_final": dt_fim, "id_conta": COD_CONTA, "page": page, "limit": limit}
            status_text.text(f"📥 Baixando página {page}... (Total: {len(all_rows)} registros)")
            
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            data_json = response.json()
            rows = data_json.get('rows', data_json.get('registros', []))
            
            if not rows: break
            all_rows.extend(rows)
            if len(rows) < limit: break
            
            page += 1
            progress_bar.progress(min(page * 2, 100))
            
        status_text.empty()
        progress_bar.empty()
        
        if page > MAX_PAGES: st.toast(f"⚠️ Limite de segurança atingido. Analisando os primeiros {len(all_rows)} registros.", icon="🛑")
        if not all_rows: return pd.DataFrame()
        
        df = pd.DataFrame(all_rows)
        if 'descricao_caminho_completo' in df.columns: df['classificacao'] = df['descricao_caminho_completo']
        
        cols = ['id_atendimento', 'data_entrada', 'telefone', 'contato', 'tipo_atendimento', 'agente', 'classificacao', 'servico', 'qtd_agente', 'uf', 'protocolo', 'tipo_integracao', 'id_contato', 'cpf']
        for col in cols: 
            if col not in df.columns: df[col] = ''
        
        df['classificacao'] = df['classificacao'].fillna('Não Classificado').replace('', 'Não Classificado')
        df['data_entrada'] = pd.to_datetime(df['data_entrada'], errors='coerce')
        df['qtd_agente'] = pd.to_numeric(df['qtd_agente'], errors='coerce').fillna(0)
        
        return df
    except Exception as e:
        status_text.error(f"Erro no download (Pág {page}): {e}")
        return pd.DataFrame(all_rows) if all_rows else pd.DataFrame()

def get_atendimento_texto(id_atendimento):
    token = get_token()
    url = f"{API_URL}/rest/v2/atendimento"
    try:
        response = requests.get(url, headers={"Authorization": f"Bearer {token}"}, params={"codigo_atendimento": id_atendimento})
        if response.status_code != 200: return f"[Erro ID {id_atendimento}]"
        data = response.json()
        att = data[0] if isinstance(data, list) and data else (data if isinstance(data, dict) else {})
        if not att: return "[Vazio]"
        
        msgs = att.get('mensagens', [])
        if len(msgs) > 25: msgs = msgs[-25:] # Corte otimizado para GPT
        
        texto = f"\n=== PROTOCOLO: {att.get('protocolo')} ({att.get('data_entrada')}) ===\n"
        texto += f"Agente: {att.get('agente')}\n"
        for m in msgs:
            autor = str(m.get('autor', '?')).upper()
            autor = "CLIENTE" if autor in ['?', 'CLIENTE', 'CONTATO'] else ("BOT" if autor in ['BOT', 'SISTEMA'] else f"AGENTE {autor}")
            conteudo = m.get('descricao_msg', '') if m.get('tip_msg') == 'TEXTO' else f"[MÍDIA]"
            texto += f"[{m.get('data_msg', '')[11:19]}] {autor}: {conteudo}\n"
        return texto
    except: return "[Erro]"

def analisar_com_gpt(prompt_base, contexto):
    api_key = st.session_state.get('openai_key')
    if not api_key: return "⚠️ Chave da OpenAI não configurada."
    client = OpenAI(api_key=api_key)
    try:
        response = client.chat.completions.create(
            model=MODELO_GPT,
            messages=[
                {"role": "system", "content": "Especialista em CX e Telecom. Responda em Markdown."},
                {"role": "user", "content": f"{prompt_base}\n\nDADOS:\n{contexto}"}
            ],
            temperature=0.3
        )
        return response.choices[0].message.content
    except Exception as e: return f"❌ Erro GPT: {e}"

def identificar_setor(agente_nome):
    ag_up = str(agente_nome).upper()
    for setor, nomes in SETORES_DEFINICAO.items():
        for n in nomes: 
            if n in ag_up: return setor
    return "Outros"

def process_cx_data(df):
    if df.empty: return pd.DataFrame(), pd.DataFrame()
    
    df['canal_norm'] = df['tipo_integracao'].astype(str).str.upper().str.strip()
    mask = df['canal_norm'].apply(lambda x: any(c in x for c in CANAIS_PERMITIDOS))
    df = df[mask].copy()

    filtro_robo = (df['tipo_atendimento'].str.lower() == 'automático') & ((df['qtd_agente'] == 0) | (df['agente'] == ''))
    df_auto = df[filtro_robo].copy()
    df_human = df[~filtro_robo].copy()

    df_human['setor_equipe'] = df_human['agente'].apply(identificar_setor)
    
    def get_key(row):
        tel = str(row['telefone']).strip().lower()
        if tel not in ['vazio','0','','none','nan'] and len(tel)>=8: return tel
        cid = str(row['id_contato']).strip()
        if cid and cid not in ['0','']: return f"ID-{cid}"
        return f"AT-{row['id_atendimento']}"
    
    df_human['client_key'] = df_human.apply(get_key, axis=1)
    df_human['link_protocolo'] = df_human['protocolo'].apply(lambda x: f"https://ateltelecom.matrixdobrasil.ai/atendimento/view/cod_atendimento/{str(x)[-7:]}/readonly/true#atendimento-div")
    
    df_human = df_human.sort_values(by=['client_key', 'data_entrada'])
    df_human['prev_data'] = df_human.groupby('client_key')['data_entrada'].shift(1)
    df_human['prev_prot'] = df_human.groupby('client_key')['protocolo'].shift(1)
    df_human['diff_h'] = (df_human['data_entrada'] - df_human['prev_data']).dt.total_seconds() / 3600
    
    def classificar(row):
        if pd.isna(row['prev_prot']): return "🟢 Novo/Único"
        if str(row['protocolo']) == str(row['prev_prot']): return "➡️ Continuidade"
        if row['diff_h'] <= 24: return "🔴 Rechamada"
        if row['diff_h'] <= 720: return "🟡 Reincidente"
        return "🟢 Recorrente"

    df_human['status_cx'] = df_human.apply(classificar, axis=1)
    df_human['fcr_sucesso'] = True
    df_human['rech_agente'] = None; df_human['rech_data'] = None; df_human['rech_class'] = None; df_human['rech_link'] = None
    
    indices = df_human[df_human['status_cx'] == "🔴 Rechamada"].index
    for idx in indices:
        key = df_human.loc[idx, 'client_key']
        prevs = df_human[(df_human['client_key'] == key) & (df_human.index < idx)].index
        if not prevs.empty:
            pidx = prevs[-1]
            df_human.at[pidx, 'fcr_sucesso'] = False
            df_human.at[pidx, 'rech_agente'] = df_human.loc[idx, 'agente']
            df_human.at[pidx, 'rech_data'] = df_human.loc[idx, 'data_entrada']
            df_human.at[pidx, 'rech_class'] = df_human.loc[idx, 'classificacao']
            df_human.at[pidx, 'rech_link'] = df_human.loc[idx, 'link_protocolo']

    return df_human, df_auto

# ==============================================================================
# --- INTERFACE ---
# ==============================================================================

st.title("REINCIDENCIA-NATOR FINAL 💎")

with st.sidebar:
    st.header("⚙️ Configurações")
    openai_key = st.text_input("🔑 OpenAI Key", value=OPENAI_API_KEY_DEFAULT, type="password")
    if openai_key: st.session_state['openai_key'] = openai_key
    
    st.markdown("### 📅 Filtro de Data")
    d_start = st.date_input("Início", datetime.now() - timedelta(days=7))
    d_end = st.date_input("Fim", datetime.now())
    
    if 'data_raw' not in st.session_state: st.session_state.data_raw = pd.DataFrame()
    
    if st.button("🔄 CARREGAR BASE COMPLETA", type="primary"):
        st.session_state.data_raw = get_data_matrix_paginated(d_start, d_end)
        st.rerun()
    
    df_raw = st.session_state.data_raw
    selected_services = []
    if not df_raw.empty:
        st.success(f"Base: {len(df_raw)} registros")
        servicos = sorted(df_raw['servico'].dropna().unique())
        st.markdown("---")
        selected_services = st.multiselect("📂 Filtrar Setor:", servicos, default=servicos)

if not df_raw.empty:
    df_proc = df_raw[df_raw['servico'].isin(selected_services)].copy() if selected_services else df_raw.copy()
    df_valid, df_auto = process_cx_data(df_proc)
    df_met = df_valid[df_valid['status_cx'] != "➡️ Continuidade"]

    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Visão Geral", "🏆 FCR Agentes", "👥 Top Clientes", "🤖 Robô", "🧠 CÉREBRO IA"])

    with tab1:
        tot = len(df_met)
        rech = len(df_met[df_met['status_cx'] == "🔴 Rechamada"])
        fcr = ((tot-rech)/tot*100) if tot>0 else 0
        c1,c2,c3 = st.columns(3)
        with c1: ui_card("Atendimentos Únicos", tot)
        with c2: ui_card("FCR Global", f"{fcr:.2f}%", color="green")
        with c3: ui_card("Rechamadas", rech, "Crítico", "red")
        
        st.markdown("---")
        df_crit = df_met[df_met['status_cx'] == "🔴 Rechamada"]
        if not df_crit.empty:
            gc1, gc2 = st.columns([1, 2])
            with gc1: ui_card("Maior Ofensor", df_crit['classificacao'].value_counts().iloc[0], df_crit['classificacao'].value_counts().index[0], "yellow")
            with gc2: st.bar_chart(df_crit['classificacao'].value_counts().head(10))

    with tab2:
        c1, c2 = st.columns(2)
        with c1: sel_setor = st.multiselect("Filtrar Equipe:", list(SETORES_DEFINICAO.keys())+["Outros"])
        df_v = df_valid.copy(); df_c = df_valid[df_valid['status_cx']!="➡️ Continuidade"]
        if sel_setor: 
            df_v = df_v[df_v['setor_equipe'].isin(sel_setor)]
            df_c = df_c[df_c['setor_equipe'].isin(sel_setor)]
            st.info(f"FCR Equipe: {((df_c['fcr_sucesso'].sum()/len(df_c)*100) if len(df_c)>0 else 0):.2f}%")
        
        with c2: sel_ag = st.selectbox("Agente:", ["Todos"] + sorted(df_v['agente'].unique()))
        
        kpi = df_c.groupby(['agente','setor_equipe']).agg(Total=('id_atendimento','count'), Sucesso=('fcr_sucesso','sum')).reset_index()
        kpi['FCR %'] = (kpi['Sucesso']/kpi['Total'])*100
        kpi = kpi.sort_values('FCR %', ascending=False)
        
        if sel_ag == "Todos": 
            st.dataframe(kpi.style.format({'FCR %':'{:.2f}%'}).background_gradient(subset=['FCR %'], cmap='RdYlGn'), use_container_width=True, hide_index=True)
        else:
            m = kpi[kpi['agente']==sel_ag]
            if not m.empty:
                ui_card("FCR Agente", f"{m['FCR %'].values[0]:.2f}%")
                fails = df_valid[(df_valid['agente']==sel_ag) & (~df_valid['fcr_sucesso'])]
                st.write("🔎 **Rastreabilidade da Rechamada (Onde falhou):**")
                if not fails.empty:
                    st.dataframe(
                        fails[['data_entrada','client_key','classificacao','link_protocolo','rech_data','rech_agente','rech_class','rech_link']], 
                        use_container_width=True, hide_index=True, 
                        column_config={
                            "link_protocolo": st.column_config.LinkColumn("Link Origem", display_text="🔗 Abrir"),
                            "rech_link": st.column_config.LinkColumn("Link Rechamada", display_text="🔗 Abrir")
                        }
                    )
                else: st.success("Sem falhas!")

    with tab3:
        rank = df_met['client_key'].value_counts().reset_index(); rank.columns=['ID','Qtd']
        for i,r in rank.head(30).iterrows():
            sub = df_valid[df_valid['client_key']==r['ID']]
            n = sub['contato'].iloc[0]; f = sub['telefone'].iloc[0]; s = sub['status_cx'].iloc[-1]; ic = "🔴" if "Rechamada" in s else "🟢"
            with st.expander(f"{i+1}º | {n} | {f} | {r['Qtd']} Prots | {ic} {s}"):
                st.dataframe(sub[['data_entrada','agente','classificacao','status_cx','link_protocolo']], use_container_width=True, hide_index=True, column_config={"link_protocolo": st.column_config.LinkColumn("Abrir", display_text="🔗 Abrir Atendimento")})

    with tab4: st.dataframe(df_auto.head(50), use_container_width=True)

    # --- ABA 5: IA COMPLETA (SEM CORTES) ---
    with tab5:
        st.header("🧠 Central de Inteligência CX (GPT)")
        if not st.session_state.get('openai_key'): st.warning("Insira a chave GPT na barra lateral.")
        else:
            mode = st.radio("Modo:", ["👤 Jornada do Cliente", "🔍 Buscar por CPF", "🎧 Auditoria de Agente", "🏷️ Diagnóstico de Gargalo"], horizontal=True)
            st.divider()

            # 1. JORNADA
            if mode == "👤 Jornada do Cliente":
                crit = df_valid[df_valid['status_cx'].str.contains("Crítico|Mensal", na=False)].copy()
                if not crit.empty:
                    rk = crit['client_key'].value_counts().reset_index(); rk.columns=['k','q']
                    nm = crit.drop_duplicates('client_key').set_index('client_key')['contato'].to_dict()
                    sel = st.selectbox("Selecione Cliente:", rk['k'].tolist(), format_func=lambda x: f"{nm.get(x)} | {rk[rk['k']==x]['q'].values[0]} Atend.")
                    if sel:
                        sub = df_valid[df_valid['client_key']==sel].sort_values('data_entrada')
                        st.dataframe(sub[['data_entrada','agente','classificacao','link_protocolo']], use_container_width=True, column_config={"link_protocolo": st.column_config.LinkColumn("Link", display_text="🔗 Abrir")})
                        if st.button("✨ Analisar Jornada", type="primary"):
                            with st.spinner("Lendo..."):
                                txt = "\n".join([get_atendimento_texto(id) for id in sub['id_atendimento']])
                                st.markdown(analisar_com_gpt("Analise a jornada deste cliente reincidente. Identifique a causa raiz e o sentimento.", txt))
                else: st.info("Sem clientes críticos.")
            
            # 2. BUSCA CPF
            elif mode == "🔍 Buscar por CPF":
                cpf = st.text_input("CPF:")
                if cpf and 'cpf' in df_valid.columns:
                    mask = df_valid['cpf'].astype(str).str.replace(r'\D','',regex=True).str.contains(''.join(filter(str.isdigit, cpf)))
                    sub = df_valid[mask]
                    if not sub.empty:
                        st.dataframe(sub[['data_entrada','agente','link_protocolo']], use_container_width=True, column_config={"link_protocolo": st.column_config.LinkColumn("Link", display_text="🔗 Abrir")})
                        if st.button("✨ Analisar Histórico", type="primary"):
                             with st.spinner("Lendo..."):
                                txt = "\n".join([get_atendimento_texto(id) for id in sub['id_atendimento']])
                                st.markdown(analisar_com_gpt("Analise o histórico e perfil deste CPF.", txt))
                    else: st.warning("Não encontrado.")
            
            # 3. AUDITORIA AGENTE
            elif mode == "🎧 Auditoria de Agente":
                agentes = sorted(df_valid['agente'].unique())
                sel_ag = st.selectbox("Agente:", agentes)
                falhas = df_valid[(df_valid['agente'] == sel_ag) & (~df_valid['fcr_sucesso'])]
                st.write(f"Falhas FCR: {len(falhas)}")
                if not falhas.empty:
                    st.dataframe(falhas[['data_entrada','classificacao','link_protocolo']], use_container_width=True, column_config={"link_protocolo": st.column_config.LinkColumn("Link", display_text="🔗 Abrir")})
                    if st.button("✨ Auditar Falhas", type="primary"):
                        with st.spinner("Auditando..."):
                            ids = falhas['id_atendimento'].head(3).tolist()
                            txt = "\n".join([get_atendimento_texto(id) for id in ids])
                            prompt = """Atue como Auditor de Qualidade Rigoroso.
                            Analise as transcrições onde houve falha de FCR.
                            1. Diagnóstico do Erro (Técnico/Comportamental)
                            2. Nota Soft Skills (0-10)
                            3. Feedback para o agente."""
                            st.markdown(analisar_com_gpt(prompt, txt))

            # 4. GARGALO
            elif mode == "🏷️ Diagnóstico de Gargalo":
                rechs = df_valid[df_valid['status_cx'] == "🔴 Rechamada"]
                if not rechs.empty:
                    top = rechs['classificacao'].value_counts().index.tolist()
                    sel_c = st.selectbox("Classificação:", top)
                    amostra = rechs[rechs['classificacao'] == sel_c]
                    st.dataframe(amostra.head(5)[['data_entrada','telefone','link_protocolo']], use_container_width=True, column_config={"link_protocolo": st.column_config.LinkColumn("Link", display_text="🔗 Abrir")})
                    if st.button("✨ Diagnosticar", type="primary"):
                        with st.spinner("Analisando..."):
                            ids = amostra.sample(min(5, len(amostra)))['id_atendimento'].tolist()
                            txt = "\n".join([get_atendimento_texto(id) for id in ids])
                            st.markdown(analisar_com_gpt(f"Analise esta amostra de chamados sobre '{sel_c}'. Qual o padrão do problema?", txt))
                else: st.info("Sem rechamadas.")

else: st.info("Clique em CARREGAR DADOS.")