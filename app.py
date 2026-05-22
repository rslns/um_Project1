import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


st.set_page_config(
    page_title="UAC Care Transition Analytics",
    page_icon="🧒",
    layout="wide"
)


@st.cache_data
def load_data():
    df = pd.read_csv('HHS_Unaccompanied_Alien_Children_Program.csv')
    df = df.dropna(how='all').reset_index(drop=True)
    df['Children in HHS Care'] = df['Children in HHS Care'].str.replace(
        ',', '').astype(int)
    df['Date'] = pd.to_datetime(df['Date'])
    df.columns = ['date', 'apprehended', 'cbp_custody',
                  'transferred', 'hhs_care', 'discharged']
    int_cols = ['apprehended', 'cbp_custody', 'transferred', 'discharged']
    df[int_cols] = df[int_cols].astype(int)
    df = df.sort_values('date').reset_index(drop=True)
    df = df.set_index('date')

    # KPIs
    df['transfer_efficiency'] = df['transferred'] / df['cbp_custody']
    df['discharge_effectiveness'] = df['discharged'] / df['hhs_care']
    df['pipeline_throughput'] = (df['transferred'] + df['discharged']) / \
        (df['apprehended'] + df['transferred'])
    df['daily_net'] = df['apprehended'] - df['discharged']
    df['cumulative_backlog'] = df['daily_net'].cumsum()
    df['outcome_stability'] = df['discharge_effectiveness'].rolling(
        window=7).std()
    df['hhs_change'] = df['hhs_care'].diff()
    return df


df = load_data()

st.sidebar.image(
    "https://www.hhs.gov/sites/default/files/hhs-logo.png", width=120)
st.sidebar.title("UAC Analytics")
st.sidebar.markdown("**U.S. Department of Health & Human Services**")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigate",
    [
        "📊 Executive Overview",
        "🔄 Pipeline Efficiency",
        "📦 Backlog & Bottlenecks",
        "📈 Outcome Stability"
    ]
)

st.sidebar.markdown("---")

# Date filter
st.sidebar.subheader("Filter Date Range")
min_date = df.index.min().date()
max_date = df.index.max().date()

start_date = st.sidebar.date_input(
    "Start Date", min_date, min_value=min_date, max_value=max_date)
end_date = st.sidebar.date_input(
    "End Date",   max_date, min_value=min_date, max_value=max_date)

# Apply filter
df_filtered = df.loc[str(start_date):str(end_date)]

st.sidebar.markdown("---")
st.sidebar.subheader("⚠️ System Alerts")

# Compute alert conditions
recent = df_filtered.tail(7)

avg_ter_recent = recent['transfer_efficiency'].mean()
avg_dei_recent = recent['discharge_effectiveness'].mean()
avg_ptr_recent = recent['pipeline_throughput'].mean()
bottleneck_recent = (recent['transfer_efficiency'] < 0.5).sum()
accum_recent = (recent['daily_net'] > 0).sum()

alerts_triggered = 0

# Alert 1 — Transfer efficiency
if avg_ter_recent < 0.3:
    st.sidebar.error(
        "🔴 CRITICAL\nTransfer efficiency below 0.3 for recent period")
    alerts_triggered += 1
elif avg_ter_recent < 0.5:
    st.sidebar.warning("🟠 WARNING\nTransfer efficiency below 0.5 threshold")
    alerts_triggered += 1
else:
    st.sidebar.success("🟢 Transfer Efficiency OK")

# Alert 2 — Pipeline throughput
if avg_ptr_recent < 1.0:
    st.sidebar.warning("🟠 WARNING\nPipeline throughput below break-even (1.0)")
    alerts_triggered += 1
else:
    st.sidebar.success("🟢 Pipeline Throughput OK")

# Alert 3 — Bottleneck days
if bottleneck_recent >= 5:
    st.sidebar.error("🔴 CRITICAL\n5+ bottleneck days in last 7 reports")
    alerts_triggered += 1
elif bottleneck_recent >= 3:
    st.sidebar.warning("🟠 WARNING\n3+ bottleneck days in last 7 reports")
    alerts_triggered += 1
else:
    st.sidebar.success("🟢 Bottleneck Days OK")

# Alert 4 — Accumulation
if accum_recent >= 5:
    st.sidebar.error(
        "🔴 CRITICAL\nNet accumulation 5+ of last 7 reporting days")
    alerts_triggered += 1
elif accum_recent >= 3:
    st.sidebar.warning("🟠 WARNING\nNet accumulation on 3+ recent days")
    alerts_triggered += 1
else:
    st.sidebar.success("🟢 Accumulation Rate OK")

st.sidebar.markdown("---")

if alerts_triggered == 0:
    st.sidebar.success(f"✅ All systems normal")
elif alerts_triggered <= 2:
    st.sidebar.warning(f"⚠️ {alerts_triggered} alert(s) active")
else:
    st.sidebar.error(f"🚨 {alerts_triggered} critical alerts active")
st.sidebar.markdown("---")
st.sidebar.caption(f"Dataset: {len(df_filtered):,} records")
st.sidebar.caption(f"Range: {start_date} → {end_date}")

if page == "📊 Executive Overview":

    st.title("📊 UAC Care Transition — Executive Overview")
    st.markdown(
        "**Analyzing CBP → HHS → Sponsor placement pipeline efficiency (2023–2025)**")
    st.markdown("---")

    k1, k2, k3, k4 = st.columns(4)

    avg_transfer = df_filtered['transfer_efficiency'].mean()
    avg_discharge = df_filtered['discharge_effectiveness'].mean()
    avg_throughput = df_filtered['pipeline_throughput'].mean()
    total_discharged = df_filtered['discharged'].sum()

    k1.metric(
        label="Avg Transfer Efficiency",
        value=f"{avg_transfer:.1%}",
        delta="CBP → HHS flow rate"
    )
    k2.metric(
        label="Avg Discharge Effectiveness",
        value=f"{avg_discharge:.2%}",
        delta="Daily placement rate"
    )
    k3.metric(
        label="Avg Pipeline Throughput",
        value=f"{avg_throughput:.2f}x",
        delta="Exits vs entries ratio"
    )
    k4.metric(
        label="Total Children Discharged",
        value=f"{total_discharged:,}",
        delta="Sponsor placements"
    )

    st.markdown("---")

    st.subheader("HHS Care Population Over Time")

    fig1 = go.Figure()

    fig1.add_trace(go.Scatter(
        x=df_filtered.index,
        y=df_filtered['hhs_care'],
        mode='lines',
        name='Children in HHS Care',
        line=dict(color='steelblue', width=2),
        fill='tozeroy',
        fillcolor='rgba(70,130,180,0.1)'
    ))

    # Annotate the peak
    peak_date = df_filtered['hhs_care'].idxmax()
    peak_value = df_filtered['hhs_care'].max()

    fig1.add_annotation(
        x=peak_date,
        y=peak_value,
        text=f"Peak: {peak_value:,}",
        showarrow=True,
        arrowhead=2,
        bgcolor='red',
        font=dict(color='white')
    )

    # Annotate the mass reunification event
    fig1.add_vrect(
        x0='2024-01-01', x1='2024-01-15',
        fillcolor='orange', opacity=0.15,
        annotation_text="Mass Reunification Jan 2024",
        annotation_position="top left"
    )

    fig1.update_layout(
        xaxis_title='Date',
        yaxis_title='Children in HHS Care',
        template='plotly_white',
        hovermode='x unified',
        height=450
    )

    st.plotly_chart(fig1, use_container_width=True)

    st.markdown("---")
    st.subheader("🔁 Care Pipeline Flow")
    st.markdown("**Live pipeline state based on selected date range**")

    avg_apprehended = df_filtered['apprehended'].mean()
    avg_cbp_custody = df_filtered['cbp_custody'].mean()
    avg_transferred = df_filtered['transferred'].mean()
    avg_hhs_care = df_filtered['hhs_care'].mean()
    avg_discharged = df_filtered['discharged'].mean()
    avg_ter = df_filtered['transfer_efficiency'].mean()
    avg_dei = df_filtered['discharge_effectiveness'].mean()

    col1, col2, col3, col4, col5, col6, col7 = st.columns(
        [2, 1, 2, 1, 2, 1, 2])

    with col1:
        st.markdown(f"""
        <div style="background-color:#1a6eb5;border-radius:10px;
                    padding:20px;text-align:center;color:white;">
            <h4 style="margin:0;color:white;">🚨 CBP Apprehension</h4>
            <hr style="border-color:white;opacity:0.3">
            <h2 style="margin:0;color:white;">{avg_apprehended:.0f}</h2>
            <p style="margin:0;font-size:12px;">avg children/day</p>
        </div>""", unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div style="text-align:center;padding-top:30px;">
            <h2 style="color:#1a6eb5;">→</h2>
        </div>""", unsafe_allow_html=True)

    with col3:
        st.markdown(f"""
        <div style="background-color:#e67e22;border-radius:10px;
                    padding:20px;text-align:center;color:white;">
            <h4 style="margin:0;color:white;">🏛️ CBP Custody</h4>
            <hr style="border-color:white;opacity:0.3">
            <h2 style="margin:0;color:white;">{avg_cbp_custody:.0f}</h2>
            <p style="margin:0;font-size:12px;">avg active load/day</p>
            <p style="margin:0;font-size:11px;margin-top:5px;">
                Transfer Rate: <b>{avg_ter:.1%}</b></p>
        </div>""", unsafe_allow_html=True)

    with col4:
        arrow_color = "#2ecc71" if avg_ter >= 0.7 else "#e74c3c"
        st.markdown(f"""
        <div style="text-align:center;padding-top:30px;">
            <h2 style="color:{arrow_color};">→</h2>
            <p style="font-size:10px;color:{arrow_color};">
                {avg_transferred:.0f}/day</p>
        </div>""", unsafe_allow_html=True)

    with col5:
        st.markdown(f"""
        <div style="background-color:#8e44ad;border-radius:10px;
                    padding:20px;text-align:center;color:white;">
            <h4 style="margin:0;color:white;">🏥 HHS Care</h4>
            <hr style="border-color:white;opacity:0.3">
            <h2 style="margin:0;color:white;">{avg_hhs_care:,.0f}</h2>
            <p style="margin:0;font-size:12px;">avg active load/day</p>
            <p style="margin:0;font-size:11px;margin-top:5px;">
                Discharge Rate: <b>{avg_dei:.2%}</b></p>
        </div>""", unsafe_allow_html=True)

    with col6:
        arrow_color2 = "#2ecc71" if avg_dei >= 0.02 else "#e74c3c"
        st.markdown(f"""
        <div style="text-align:center;padding-top:30px;">
            <h2 style="color:{arrow_color2};">→</h2>
            <p style="font-size:10px;color:{arrow_color2};">
                {avg_discharged:.0f}/day</p>
        </div>""", unsafe_allow_html=True)

    with col7:
        st.markdown(f"""
        <div style="background-color:#27ae60;border-radius:10px;
                    padding:20px;text-align:center;color:white;">
            <h4 style="margin:0;color:white;">🏠 Sponsor Placement</h4>
            <hr style="border-color:white;opacity:0.3">
            <h2 style="margin:0;color:white;">{avg_discharged:.0f}</h2>
            <p style="margin:0;font-size:12px;">avg placements/day</p>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    if avg_ter >= 0.7 and avg_dei >= 0.02:
        st.success(
            "✅ **Pipeline Status: HEALTHY** — Transfer and discharge rates within acceptable")
    st.markdown("---")
    st.subheader("Key Findings")

    col1, col2 = st.columns(2)

    with col1:
        st.error("🔴 **System Peak**\n\nHHS care population peaked at **11,516 children** in December 2023 — a 75% surge from January 2023 baseline of 6,566.")
        st.warning("🟠 **Mass Reunification Event**\n\nJanuary 1–15, 2024: **3,310 children** discharged in 10 days at 91% above normal daily rate.")

    with col2:
        st.success(
            "🟢 **System Depressurization**\n\nCare population reduced by **78.4%** from peak — reaching 2,484 by December 2025.")
        st.info("🔵 **Intake Collapse 2025**\n\nDaily apprehensions fell from **148/day in 2024** to **13/day in 2025** — a 91% reduction.")

elif page == "🔄 Pipeline Efficiency":

    st.title("🔄 Pipeline Efficiency Analysis")
    st.markdown(
        "**CBP → HHS transfer performance and pipeline throughput metrics**")
    st.markdown("---")

    k1, k2, k3 = st.columns(3)

    bottleneck_days = (df_filtered['transfer_efficiency'] < 0.5).sum()
    clearing_days = (df_filtered['pipeline_throughput'] > 1.0).sum()
    avg_efficiency = df_filtered['transfer_efficiency'].mean()

    k1.metric("Avg Transfer Efficiency",  f"{avg_efficiency:.1%}")
    k2.metric("Bottleneck Days (< 0.5)",  f"{bottleneck_days}")
    k3.metric("System Clearing Days",     f"{clearing_days}")

    st.markdown("---")

    st.subheader("📊 Metric View Controls")

    col_t1, col_t2 = st.columns(2)

    with col_t1:
        view_mode = st.radio(
            "Select View Mode",
            ["Ratio-based KPIs", "Raw Volume Numbers"],
            horizontal=True
        )

    with col_t2:
        show_rolling = st.checkbox("Show 30-day Rolling Average", value=True)
        show_threshold = st.checkbox("Show Threshold Lines", value=True)

    st.markdown("---")
    st.subheader("CBP → HHS Transfer Efficiency Over Time")

    fig2 = go.Figure()

    if view_mode == "Ratio-based KPIs":
        # Ratio view — transfer efficiency
        fig2.add_trace(go.Scatter(
            x=df_filtered.index,
            y=df_filtered['transfer_efficiency'],
            mode='lines',
            name='Transfer Efficiency',
            line=dict(color='darkorange', width=1.5)
        ))

        if show_rolling:
            fig2.add_trace(go.Scatter(
                x=df_filtered.index,
                y=df_filtered['transfer_efficiency'].rolling(30).mean(),
                mode='lines',
                name='30-day Average',
                line=dict(color='red', width=2, dash='dash')
            ))

        if show_threshold:
            fig2.add_hline(
                y=1.0, line_dash='dot', line_color='green',
                annotation_text='Full Efficiency (1.0)'
            )
            fig2.add_hline(
                y=0.5, line_dash='dot', line_color='red',
                annotation_text='Bottleneck Threshold (0.5)'
            )

        fig2.update_layout(
            xaxis_title='Date',
            yaxis_title='Transfer Efficiency Ratio',
            template='plotly_white',
            hovermode='x unified',
            height=400
        )

    else:
        # Raw volume view — transferred vs cbp_custody
        fig2.add_trace(go.Scatter(
            x=df_filtered.index,
            y=df_filtered['cbp_custody'],
            mode='lines',
            name='CBP Custody (Active Load)',
            line=dict(color='steelblue', width=1.5)
        ))

        fig2.add_trace(go.Scatter(
            x=df_filtered.index,
            y=df_filtered['transferred'],
            mode='lines',
            name='Daily Transfers to HHS',
            line=dict(color='darkorange', width=1.5)
        ))

        if show_rolling:
            fig2.add_trace(go.Scatter(
                x=df_filtered.index,
                y=df_filtered['transferred'].rolling(30).mean(),
                mode='lines',
                name='30-day Avg Transfers',
                line=dict(color='red', width=2, dash='dash')
            ))

        fig2.update_layout(
            xaxis_title='Date',
            yaxis_title='Number of Children',
            template='plotly_white',
            hovermode='x unified',
            height=400
        )

    st.plotly_chart(fig2, use_container_width=True)

    st.markdown("---")

    st.subheader("Pipeline Throughput Distribution")

    col1, col2 = st.columns(2)

    with col1:
        # Throughput over time
        fig3 = go.Figure()

        fig3.add_trace(go.Scatter(
            x=df_filtered.index,
            y=df_filtered['pipeline_throughput'].clip(upper=5),
            mode='lines',
            name='Pipeline Throughput',
            line=dict(color='purple', width=1.5)
        ))

        fig3.add_hline(
            y=1.0,
            line_dash='dash',
            line_color='red',
            annotation_text='Break-even (1.0)'
        )

        fig3.update_layout(
            title='Throughput Over Time (capped at 5x)',
            xaxis_title='Date',
            yaxis_title='Throughput Ratio',
            template='plotly_white',
            height=350
        )

        st.plotly_chart(fig3, use_container_width=True)

    with col2:
        # Yearly efficiency comparison bar chart
        yearly = df_filtered.groupby(df_filtered.index.year).agg(
            avg_transfer=('transfer_efficiency', 'mean'),
            bottleneck_days=('transfer_efficiency', lambda x: (x < 0.5).sum())
        ).reset_index()
        yearly.columns = ['Year', 'Avg Efficiency', 'Bottleneck Days']

        fig4 = go.Figure()

        fig4.add_trace(go.Bar(
            x=yearly['Year'].astype(str),
            y=yearly['Avg Efficiency'],
            name='Avg Transfer Efficiency',
            marker_color=['#2ecc71', '#f39c12', '#e74c3c']
        ))

        fig4.update_layout(
            title='Avg Transfer Efficiency by Year',
            xaxis_title='Year',
            yaxis_title='Efficiency Ratio',
            template='plotly_white',
            height=350
        )

        st.plotly_chart(fig4, use_container_width=True)

    st.markdown("---")
    st.subheader("Efficiency Insights")

    col1, col2 = st.columns(2)
    with col1:
        st.warning("🟠 **Efficiency Decline**\n\nTransfer efficiency dropped from **83% in 2023** to **46% in 2025** — driven by volume collapse, not operational failure.")
    with col2:
        st.error("🔴 **Bottleneck Explosion**\n\nBottleneck days increased from **7 in 2023** to **156 in 2025** — mathematically amplified by near-zero intake volumes.")

elif page == "📦 Backlog & Bottlenecks":

    st.title("📦 Backlog & Bottleneck Analysis")
    st.markdown(
        "**Net flow imbalances, accumulation periods, and system stress points**")
    st.markdown("---")

    k1, k2, k3, k4 = st.columns(4)

    total_net = df_filtered['daily_net'].sum()
    accum_days = (df_filtered['daily_net'] > 0).sum()
    reduction_days = (df_filtered['daily_net'] < 0).sum()
    max_backlog = df_filtered['cumulative_backlog'].min()

    k1.metric("Total Net Flow",          f"{total_net:,}")
    k2.metric("Accumulation Days",       f"{accum_days}")
    k3.metric("Reduction Days",          f"{reduction_days}")
    k4.metric("Peak Cumulative Backlog", f"{max_backlog:,}")

    st.markdown("---")

    st.subheader("Cumulative Backlog Over Time")

    fig5 = go.Figure()

    fig5.add_trace(go.Scatter(
        x=df_filtered.index,
        y=df_filtered['cumulative_backlog'],
        mode='lines',
        name='Cumulative Backlog',
        line=dict(color='crimson', width=2),
        fill='tozeroy',
        fillcolor='rgba(220,20,60,0.1)'
    ))

    fig5.add_hline(
        y=0,
        line_dash='dash',
        line_color='black',
        annotation_text='Zero Backlog Line'
    )

    # Annotate the maximum reduction point
    max_reduction_date = df_filtered['cumulative_backlog'].idxmin()
    max_reduction_value = df_filtered['cumulative_backlog'].min()

    fig5.add_annotation(
        x=max_reduction_date,
        y=max_reduction_value,
        text=f"Max Reduction: {max_reduction_value:,}",
        showarrow=True,
        arrowhead=2,
        bgcolor='crimson',
        font=dict(color='white')
    )

    fig5.update_layout(
        xaxis_title='Date',
        yaxis_title='Cumulative Net Children',
        template='plotly_white',
        hovermode='x unified',
        height=400
    )

    st.plotly_chart(fig5, use_container_width=True)

    st.markdown("---")

    st.subheader("Monthly Apprehensions vs Discharges")

    df_monthly = df_filtered.copy()
    df_monthly['year'] = df_monthly.index.year
    df_monthly['month'] = df_monthly.index.month

    monthly = df_monthly.groupby(['year', 'month']).agg(
        avg_apprehended=('apprehended', 'mean'),
        total_discharged=('discharged', 'sum')
    ).reset_index()

    monthly['period'] = pd.to_datetime(
        monthly[['year', 'month']].assign(day=1))

    fig6 = go.Figure()

    fig6.add_trace(go.Bar(
        x=monthly['period'],
        y=monthly['avg_apprehended'],
        name='Avg Daily Apprehensions',
        marker_color='steelblue'
    ))

    fig6.add_trace(go.Bar(
        x=monthly['period'],
        y=monthly['total_discharged'],
        name='Total Monthly Discharges',
        marker_color='green',
        visible='legendonly'
    ))

    fig6.update_layout(
        xaxis_title='Month',
        yaxis_title='Children',
        template='plotly_white',
        barmode='group',
        hovermode='x unified',
        height=400
    )

    st.plotly_chart(fig6, use_container_width=True)

    st.markdown("---")

    st.subheader("Daily Net Flow (Apprehensions − Discharges)")

    fig7 = go.Figure()

    fig7.add_trace(go.Bar(
        x=df_filtered.index,
        y=df_filtered['daily_net'],
        name='Daily Net',
        marker_color=df_filtered['daily_net'].apply(
            lambda x: 'crimson' if x > 0 else 'steelblue'
        )
    ))

    fig7.add_hline(y=0, line_dash='dash', line_color='black')

    fig7.update_layout(
        xaxis_title='Date',
        yaxis_title='Net Children (Apprehended − Discharged)',
        template='plotly_white',
        hovermode='x unified',
        height=350
    )

    st.plotly_chart(fig7, use_container_width=True)

    st.markdown("---")
    st.subheader("Backlog Insights")

    col1, col2 = st.columns(2)
    with col1:
        st.success("🟢 **Never Net Positive**\n\nThe cumulative backlog was **always negative** across all 3 years — discharges consistently outpaced apprehensions.")
    with col2:
        st.info("🔵 **Peak Reduction**\n\nMaximum system clearance of **57,516 net children** achieved by early 2025 — driven by sustained discharge performance.")

elif page == "📈 Outcome Stability":

    st.title("📈 Placement Outcome Stability Analysis")
    st.markdown(
        "**Discharge effectiveness trends and placement consistency metrics**")
    st.markdown("---")

    k1, k2, k3, k4 = st.columns(4)

    avg_effectiveness = df_filtered['discharge_effectiveness'].mean()
    max_effectiveness = df_filtered['discharge_effectiveness'].max()
    avg_stability = df_filtered['outcome_stability'].mean()
    total_apprehended = df_filtered['apprehended'].sum()

    k1.metric("Avg Discharge Effectiveness", f"{avg_effectiveness:.2%}")
    k2.metric("Peak Discharge Effectiveness", f"{max_effectiveness:.2%}")
    k3.metric("Avg Outcome Volatility",       f"{avg_stability:.4f}")
    k4.metric("Total Children Apprehended",   f"{total_apprehended:,}")

    st.markdown("---")

    st.subheader("Discharge Effectiveness Over Time")

    fig8 = go.Figure()

    fig8.add_trace(go.Scatter(
        x=df_filtered.index,
        y=df_filtered['discharge_effectiveness'],
        mode='lines',
        name='Discharge Effectiveness',
        line=dict(color='green', width=1.5)
    ))

    # 30-day rolling average
    fig8.add_trace(go.Scatter(
        x=df_filtered.index,
        y=df_filtered['discharge_effectiveness'].rolling(30).mean(),
        mode='lines',
        name='30-day Average',
        line=dict(color='darkgreen', width=2, dash='dash')
    ))

    # Annotate Jan 2024 mass reunification
    fig8.add_vrect(
        x0='2024-01-01', x1='2024-01-15',
        fillcolor='orange', opacity=0.15,
        annotation_text="Mass Reunification",
        annotation_position="top left"
    )

    fig8.update_layout(
        xaxis_title='Date',
        yaxis_title='Discharge Effectiveness Ratio',
        template='plotly_white',
        hovermode='x unified',
        height=400
    )

    st.plotly_chart(fig8, use_container_width=True)

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Outcome Stability Over Time")

        fig9 = go.Figure()

        fig9.add_trace(go.Scatter(
            x=df_filtered.index,
            y=df_filtered['outcome_stability'],
            mode='lines',
            name='7-day Rolling Std',
            line=dict(color='purple', width=1.5),
            fill='tozeroy',
            fillcolor='rgba(128,0,128,0.1)'
        ))

        fig9.update_layout(
            xaxis_title='Date',
            yaxis_title='Rolling Std of Discharge Effectiveness',
            template='plotly_white',
            hovermode='x unified',
            height=350
        )

        st.plotly_chart(fig9, use_container_width=True)

    with col2:
        st.subheader("Yearly Performance Breakdown")

        yearly_perf = df_filtered.groupby(df_filtered.index.year).agg(
            avg_discharge_effectiveness=('discharge_effectiveness', 'mean'),
            avg_transfer_efficiency=('transfer_efficiency', 'mean'),
            avg_throughput=('pipeline_throughput', 'mean'),
            total_discharged=('discharged', 'sum'),
            total_apprehended=('apprehended', 'sum')
        ).reset_index()

        yearly_perf.columns = [
            'Year', 'Discharge Effectiveness',
            'Transfer Efficiency', 'Pipeline Throughput',
            'Total Discharged', 'Total Apprehended'
        ]

        yearly_perf['Year'] = yearly_perf['Year'].astype(str)

        fig10 = go.Figure()

        fig10.add_trace(go.Bar(
            x=yearly_perf['Year'],
            y=yearly_perf['Discharge Effectiveness'],
            name='Discharge Effectiveness',
            marker_color='green'
        ))

        fig10.add_trace(go.Bar(
            x=yearly_perf['Year'],
            y=yearly_perf['Transfer Efficiency'],
            name='Transfer Efficiency',
            marker_color='steelblue'
        ))

        fig10.update_layout(
            barmode='group',
            xaxis_title='Year',
            yaxis_title='Ratio',
            template='plotly_white',
            height=350
        )

        st.plotly_chart(fig10, use_container_width=True)

    st.markdown("---")

    st.subheader("Yearly Summary Table")

    display_df = yearly_perf.copy()
    display_df['Discharge Effectiveness'] = display_df['Discharge Effectiveness'].map(
        '{:.2%}'.format)
    display_df['Transfer Efficiency'] = display_df['Transfer Efficiency'].map(
        '{:.2%}'.format)
    display_df['Pipeline Throughput'] = display_df['Pipeline Throughput'].map(
        '{:.2f}x'.format)
    display_df['Total Discharged'] = display_df['Total Discharged'].map(
        '{:,}'.format)
    display_df['Total Apprehended'] = display_df['Total Apprehended'].map(
        '{:,}'.format)

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.markdown("---")

    st.subheader("Stability Insights")

    col1, col2 = st.columns(2)
    with col1:
        st.warning("🟠 **Effectiveness Decline**\n\nDischarge effectiveness dropped sharply after Jan 2025 — not due to poor case management but because **fewer children remain in care** to discharge.")
        st.error("🔴 **Volume Collapse**\n\nTotal apprehensions fell from **43,032 in 2024** to near zero in 2025 — the pipeline dried up at the source.")

    with col2:
        st.success("🟢 **Stability Improved**\n\nOutcome volatility reduced to near zero in 2025 — system operates with high consistency at low volume.")
        st.info("🔵 **Reunification Record**\n\nOver the full 3-year period, the system processed and discharged children consistently — cumulative backlog never turned positive.")
