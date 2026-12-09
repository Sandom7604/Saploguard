import plotly.graph_objects as go


GREEN = "#8bd2a2"
MINT = "#c0e7c7"
AMBER = "#dfbd7e"
GRID = "rgba(174, 207, 183, 0.09)"
TEXT = "#88a392"


def _base_figure():
    fig = go.Figure()
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Manrope, sans-serif", "color": TEXT, "size": 11},
        margin={"l": 8, "r": 12, "t": 12, "b": 8},
        height=300,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "font": {"size": 10},
        },
        hovermode="x unified",
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor=GRID,
        tickfont={"color": TEXT, "size": 10},
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=GRID,
        zeroline=False,
        tickfont={"color": TEXT, "size": 10},
        title=None,
    )
    return fig


def make_environment_chart(readings):
    times = [row["Time"] for row in readings]
    fig = _base_figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=[row["Moisture ADC"] for row in readings],
            name="Soil moisture",
            mode="lines",
            line={"color": GREEN, "width": 2.5, "shape": "spline"},
            fill="tozeroy",
            fillcolor="rgba(139, 210, 162, 0.07)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=[row["Light ADC"] for row in readings],
            name="Light",
            mode="lines",
            line={"color": AMBER, "width": 2, "shape": "spline"},
        )
    )
    fig.update_layout(yaxis={"range": [0, 1023], "title": "Raw ADC (0–1023)"})
    return fig


def make_moisture_chart(readings):
    times = [row["Time"] for row in readings]
    fig = _base_figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=[row["Moisture ADC"] for row in readings],
            name="Soil moisture probe",
            mode="lines+markers",
            line={"color": GREEN, "width": 2.7, "shape": "spline"},
            marker={"size": 5, "color": MINT},
            fill="tozeroy",
            fillcolor="rgba(139, 210, 162, 0.07)",
        )
    )
    fig.update_layout(yaxis={"range": [0, 1023], "title": "Raw ADC (0–1023)"})
    return fig
