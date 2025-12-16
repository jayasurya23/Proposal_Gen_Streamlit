import streamlit as st
import pandas as pd
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, DataReturnMode, JsCode
from st_aggrid.shared import ColumnsAutoSizeMode
from datetime import datetime, timedelta
import json
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, NextPageTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import os
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import uuid
import io
import math
import tempfile

# --- Page and Session State Setup ---
st.set_page_config(
    page_title="Castillo Engineering Proposal Generator",
    page_icon="🏗️",
    layout="wide",
)

# Initialize session state only once
if 'initialized' not in st.session_state:
    st.session_state.initialized = True
    st.session_state.template_items = []
    st.session_state.project_name = "Sample Project"
    st.session_state.company_name = "Castillo Engineering"
    st.session_state.project_start_date = datetime.today().strftime("%m/%d/%y")
    st.session_state.logo_bytes = None
    st.session_state.client_logo_bytes = None
    st.session_state.include_gantt = True
    st.session_state.item_id_map = {}
    st.session_state.selected_item_id = None
    st.session_state.show_add_dialog = False
    st.session_state.show_predecessor_dialog = False
    st.session_state.expanded_ids = set()


# --- Data Classes and Core Logic ---
class ProposalItem:
    """Represents a single task or milestone in the project."""
    def __init__(self, name, duration=0, price=0, start_date="", is_milestone=False, indent_level=0, parent=None):
        self.name = name
        self.duration = duration
        self.price = price
        self.start_date = start_date
        self.end_date = ""
        self.is_milestone = is_milestone
        self.indent_level = indent_level
        self.enabled = True
        self.children = []
        self.parent = parent
        self.id = str(uuid.uuid4())
        self.predecessor_id = None
        self.predecessor_type = 'FS'
        self.lag = 0

    def to_dict(self):
        return {
            'name': self.name, 'duration': self.duration, 'price': self.price,
            'start_date': self.start_date, 'end_date': self.end_date,
            'is_milestone': self.is_milestone, 'indent_level': self.indent_level,
            'enabled': self.enabled, 'id': self.id,
            'predecessor_id': self.predecessor_id, 'predecessor_type': self.predecessor_type,
            'lag': self.lag, 'children': [child.to_dict() for child in self.children]
        }

    @classmethod
    def from_dict(cls, data, parent=None):
        item = cls(
            data['name'], math.ceil(float(data.get('duration', 0))),
            data.get('price', 0), data.get('start_date', ''),
            data.get('is_milestone', False), data.get('indent_level', 0), parent
        )
        item.end_date = data.get('end_date', '')
        item.enabled = data.get('enabled', True)
        item.id = data.get('id', str(uuid.uuid4()))
        item.predecessor_id = data.get('predecessor_id')
        item.predecessor_type = data.get('predecessor_type', 'FS')
        item.lag = data.get('lag', 0)
        item.children = [ProposalItem.from_dict(child_data, item) for child_data in data.get('children', [])]
        return item

def create_template_structure():
    """Creates the default project plan structure."""
    items = []
    all_tasks = []

    def collect_all_tasks(item_list):
        for item in item_list:
            if not item.is_milestone:
                all_tasks.append(item)
            if item.children:
                collect_all_tasks(item.children)

    # Define structure using ProposalItem instances
    proj_init = ProposalItem("Project Initiation", is_milestone=True)
    proj_init.children = [
        ProposalItem("Deposit & Contract Signed", parent=proj_init, indent_level=1),
        ProposalItem("Notice to Proceed", parent=proj_init, indent_level=1),
        ProposalItem("Civil Start - Civil Due Diligence", duration=1, parent=proj_init, indent_level=1),
        ProposalItem("Electrical Start - Electrical Due Diligence", duration=1, parent=proj_init, indent_level=1),
    ]
    items.append(proj_init)

    civil_eng = ProposalItem("Civil Engineering", is_milestone=True)
    design_30_civil = ProposalItem("30% Design", is_milestone=True, parent=civil_eng, indent_level=1)
    design_30_civil.children = [
        ProposalItem("30% - Planset/ Basis of Design", 20, 20000, parent=design_30_civil, indent_level=2),
        ProposalItem("Pre-Development Hydrology Study", 10, 10000, parent=design_30_civil, indent_level=2),
        ProposalItem("Client Review", 10, parent=design_30_civil, indent_level=2),
    ]
    design_60_civil = ProposalItem("60% Design", is_milestone=True, parent=civil_eng, indent_level=1)
    design_60_civil.children = [
        ProposalItem("60% - Planset", 25, 110000, parent=design_60_civil, indent_level=2),
        ProposalItem("Stormwater Pollution Prevention Plan", 10, 6000, parent=design_60_civil, indent_level=2),
        ProposalItem("Post-Development Hydrology Study", 10, 15000, parent=design_60_civil, indent_level=2),
        ProposalItem("Stormwater Management Report", 15, 12000, parent=design_60_civil, indent_level=2),
        ProposalItem("Client Review", 10, parent=design_60_civil, indent_level=2),
    ]
    design_90_civil = ProposalItem("90% Design", is_milestone=True, parent=civil_eng, indent_level=1)
    design_90_civil.children = [
        ProposalItem("90% - Planset", 5, 35000, parent=design_90_civil, indent_level=2),
        ProposalItem("Client Review", 10, parent=design_90_civil, indent_level=2),
    ]
    ifc_design_civil = ProposalItem("IFC Design", is_milestone=True, parent=civil_eng, indent_level=1)
    ifc_design_civil.children = [ProposalItem("IFC - Planset", 15, 56500, parent=ifc_design_civil, indent_level=2)]
    studies_update_civil = ProposalItem("Studies Updates", 5, 6500, is_milestone=True, parent=civil_eng, indent_level=1)
    studies_update_civil.children = [
        ProposalItem("Stormwater Pollution Prevention Plan", 5, 1000, parent=studies_update_civil, indent_level=2),
        ProposalItem("Post-Development Hydrology Study", 5, 2500, parent=studies_update_civil, indent_level=2),
        ProposalItem("Stormwater Management Report", 5, 3000, parent=studies_update_civil, indent_level=2),
    ]
    civil_eng.children = [design_30_civil, design_60_civil, design_90_civil, ifc_design_civil, studies_update_civil]
    items.append(civil_eng)

    elec_eng = ProposalItem("Electrical Engineering", is_milestone=True)
    design_30_elec = ProposalItem("30% Design", is_milestone=True, parent=elec_eng, indent_level=1)
    design_30_elec.children = [
        ProposalItem("30% - Planset/Basis of Design", 11, 40000, parent=design_30_elec, indent_level=2),
        ProposalItem("Reactive Power Study", 6, 18500, parent=design_30_elec, indent_level=2),
        ProposalItem("MV - Short Circuit Study", 5, 6500, parent=design_30_elec, indent_level=2),
        ProposalItem("SAM Model", 3, 5000, parent=design_30_elec, indent_level=2),
        ProposalItem("PV SYST", 3, 5000, parent=design_30_elec, indent_level=2),
        ProposalItem("Client Review", 10, parent=design_30_elec, indent_level=2),
    ]
    design_60_elec = ProposalItem("60% Design", is_milestone=True, parent=elec_eng, indent_level=1)
    design_60_elec.children = [
        ProposalItem("60% - Planset", 14, 80000, parent=design_60_elec, indent_level=2),
        ProposalItem("DC - Short Circuit Study", 3, 6500, parent=design_60_elec, indent_level=2),
        ProposalItem("Under Ground Cable Thermal Study", 8, 10000, parent=design_60_elec, indent_level=2),
        ProposalItem("Grounding Study", 8, 13000, parent=design_60_elec, indent_level=2),
        ProposalItem("Client Review", 10, parent=design_60_elec, indent_level=2),
    ]
    design_90_elec = ProposalItem("90% Design", is_milestone=True, parent=elec_eng, indent_level=1)
    design_90_elec.children = [
        ProposalItem("90% - Planset", 13, 63500, parent=design_90_elec, indent_level=2),
        ProposalItem("Load Flow Study", 2, 13000, parent=design_90_elec, indent_level=2),
        ProposalItem("Coordination Study", 2, 9500, parent=design_90_elec, indent_level=2),
        ProposalItem("Arc Flash Study", 5, 13000, parent=design_90_elec, indent_level=2),
        ProposalItem("Client Review", 10, parent=design_90_elec, indent_level=2),
    ]
    ifc_design_elec = ProposalItem("IFC Design", is_milestone=True, parent=elec_eng, indent_level=1)
    ifc_design_elec.children = [ProposalItem("IFC - Planset", 10, 13000, parent=ifc_design_elec, indent_level=2)]
    elec_eng.children = [design_30_elec, design_60_elec, design_90_elec, ifc_design_elec]
    items.append(elec_eng)

    struct_eng = ProposalItem("Structural Engineering", is_milestone=True)
    struct_eng.children = [ProposalItem("Structural Engineering (Except racking foundation design)", 10, 25000, parent=struct_eng, indent_level=1)]
    items.append(struct_eng)

    items.append(ProposalItem("Project Closeout", is_milestone=True))
    
    # Set default sequential predecessors
    collect_all_tasks(items)
    for i in range(1, len(all_tasks)):
        all_tasks[i].predecessor_id = all_tasks[i-1].id

    return items

def build_id_map(items):
    id_map = {}
    def traverse(item_list):
        for item in item_list:
            id_map[item.id] = item
            if item.children:
                traverse(item.children)
    traverse(items)
    return id_map

def flatten_items_to_dataframe(items, expanded_ids):
    """Convert hierarchical items to a flat list for AgGrid, respecting expansion state."""
    rows = []
    
    def process_item(item, parent_id=None):
        # Add the item itself
        predecessor_name = ""
        if item.predecessor_id and item.predecessor_id in st.session_state.item_id_map:
            pred_item = st.session_state.item_id_map[item.predecessor_id]
            lag_str = f" +{item.lag}d" if item.lag > 0 else f" {item.lag}d" if item.lag < 0 else ""
            predecessor_name = f"{pred_item.name[:20]}{lag_str}"
        
        # Determine expand/collapse icon
        if item.children:
            icon = '▼' if item.id in expanded_ids else '▶'
        else:
            icon = ' ' # No icon for leaf nodes

        rows.append({
            'id': item.id,
            'name': f"{'    ' * item.indent_level}{icon} {item.name}",
            'duration': item.duration, 'price': item.price,
            'start_date': item.start_date, 'end_date': item.end_date,
            'predecessor': predecessor_name, 'type': item.predecessor_type,
            'enabled': item.enabled, 'is_milestone': item.is_milestone,
            'has_children': len(item.children) > 0, 'parent_id': parent_id,
            'indent_level': item.indent_level
        })
        
        # If expanded, process children
        if item.id in expanded_ids and item.children:
            for child in item.children:
                process_item(child, item.id)

    for item in items:
        process_item(item)
        
    return pd.DataFrame(rows)

def rebuild_tree_from_reordered_df(df):
    """Reconstructs the nested ProposalItem list from the reordered AgGrid dataframe."""
    if df.empty:
        return []

    rebuilt_top_level_items = []
    items_by_id = {row['id']: st.session_state.item_id_map[row['id']] for _, row in df.iterrows()}
    
    # Clear all existing parent-child relationships
    for item in items_by_id.values():
        item.children = []

    # Rebuild the tree structure from the flat list
    for _, row in df.iterrows():
        item = items_by_id[row['id']]
        parent_id = row['parent_id']
        if pd.isna(parent_id):
            rebuilt_top_level_items.append(item)
        else:
            parent_item = items_by_id.get(parent_id)
            if parent_item:
                parent_item.children.append(item)

    return rebuilt_top_level_items

def calculate_all_dates():
    """Calculates all start/end dates based on dependencies."""
    all_tasks = [item for item in st.session_state.item_id_map.values() if item.enabled and not item.is_milestone]
    
    def add_business_days(start_date_str, days_to_add):
        if not start_date_str: return ""
        try:
            current_date = datetime.strptime(start_date_str, "%m/%d/%y")
        except ValueError: return ""
        
        step = timedelta(days=1) if days_to_add >= 0 else timedelta(days=-1)
        days_counted = 0
        days_to_add = int(days_to_add)
        if days_to_add > 0: days_to_add -= 1
        
        while current_date.weekday() >= 5: # Skip weekends for the start date
             current_date += timedelta(days=1)

        while days_counted < abs(days_to_add):
            current_date += step
            if current_date.weekday() < 5:
                days_counted += 1
        
        while current_date.weekday() >= 5: # Ensure end date is not a weekend
            current_date += step
            
        return current_date.strftime("%m/%d/%y")

    graph = {item.id: [] for item in all_tasks}
    in_degree = {item.id: 0 for item in all_tasks}

    for item in all_tasks:
        if item.predecessor_id and item.predecessor_id in st.session_state.item_id_map:
            pred = st.session_state.item_id_map[item.predecessor_id]
            if pred.enabled:
                graph[pred.id].append(item.id)
                in_degree[item.id] += 1

    queue = [item_id for item_id, degree in in_degree.items() if degree == 0]
    sorted_order = []
    while queue:
        u_id = queue.pop(0)
        sorted_order.append(u_id)
        if u_id in graph:
            for v_id in graph[u_id]:
                in_degree[v_id] -= 1
                if in_degree[v_id] == 0:
                    queue.append(v_id)

    if len(sorted_order) != len(all_tasks):
        st.error("A circular dependency was detected. Please fix the predecessors and try again.")
        return

    for item_id in sorted_order:
        item = st.session_state.item_id_map[item_id]
        pred_item = st.session_state.item_id_map.get(item.predecessor_id)

        if pred_item and pred_item.enabled and pred_item.end_date:
            if item.predecessor_type == 'FS': item.start_date = add_business_days(pred_item.end_date, item.lag + 1)
            elif item.predecessor_type == 'SS': item.start_date = add_business_days(pred_item.start_date, item.lag)
            elif item.predecessor_type == 'FF':
                finish_date = add_business_days(pred_item.end_date, item.lag)
                item.start_date = add_business_days(finish_date, -item.duration + 1)
            elif item.predecessor_type == 'SF':
                finish_date = add_business_days(pred_item.start_date, item.lag)
                item.start_date = add_business_days(finish_date, -item.duration + 1)
        else:
             item.start_date = st.session_state.project_start_date
        
        item.end_date = add_business_days(item.start_date, item.duration)
    
    def calculate_milestone_rollup(items):
        for item in items:
            if item.enabled and item.is_milestone and item.children:
                calculate_milestone_rollup(item.children)
                enabled_children = [c for c in item.children if c.enabled]
                if enabled_children:
                    valid_starts = [datetime.strptime(c.start_date, "%m/%d/%y") for c in enabled_children if c.start_date]
                    valid_ends = [datetime.strptime(c.end_date, "%m/%d/%y") for c in enabled_children if c.end_date]
                    if valid_starts: item.start_date = min(valid_starts).strftime("%m/%d/%y")
                    if valid_ends: item.end_date = max(valid_ends).strftime("%m/%d/%y")
                    item.duration = sum(c.duration for c in enabled_children)
                    item.price = sum(c.price for c in enabled_children)
    calculate_milestone_rollup(st.session_state.template_items)
    st.success("Dates Calculated!")
    
# --- PDF and Chart Generation ---
def create_gantt_chart_image():
    tasks = []
    def collect_tasks(items):
        for item in items:
            if item.enabled:
                if not item.is_milestone and item.start_date and item.end_date and item.duration > 0:
                    try:
                        start = datetime.strptime(item.start_date, "%m/%d/%y")
                        end = datetime.strptime(item.end_date, "%m/%d/%y")
                        tasks.append({"name": f"{' ' * item.indent_level * 2}{item.name}", "start": start, "end": end + timedelta(days=1)})
                    except ValueError: continue
                collect_tasks(item.children)
    
    collect_tasks(st.session_state.template_items)
    if not tasks: return None

    tasks.sort(key=lambda x: x["start"])
    fig, ax = plt.subplots(figsize=(10.5, 7.5))
    y_labels = [task["name"] for task in tasks]
    
    for i, task in enumerate(tasks):
        ax.barh(i, mdates.date2num(task["end"]) - mdates.date2num(task["start"]), left=mdates.date2num(task["start"]), height=0.6, align='center', color='#991f2b', edgecolor='black')

    ax.set_yticks(range(len(y_labels)))
    ax.set_yticklabels(y_labels, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel('Date', fontsize=11)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    ax.xaxis.set_minor_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.grid(True, which='major', axis='x', linestyle='-', color='gray', linewidth=0.7)
    ax.grid(True, which='minor', axis='x', linestyle='--', color='lightgray', linewidth=0.5)

    if tasks:
        min_date, max_date = min(t['start'] for t in tasks), max(t['end'] for t in tasks)
        ax.set_xlim(min_date - timedelta(days=15), max_date + timedelta(days=15))

    fig.autofmt_xdate(rotation=45, ha='right')
    fig.subplots_adjust(left=0.3, right=0.95, top=0.95, bottom=0.15)
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=300)
    plt.close(fig)
    buf.seek(0)
    return buf

def create_pdf(company_logo_bytes, client_logo_bytes):
    buffer = io.BytesIO()
    doc = BaseDocTemplate(buffer, topMargin=0.5*inch, bottomMargin=0.4*inch, leftMargin=0.3*inch, rightMargin=0.3*inch)
    
    portrait_frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='portrait_frame')
    l_width, l_height = landscape(letter)
    landscape_frame = Frame(doc.leftMargin, doc.bottomMargin, 
                            l_width - doc.leftMargin - doc.rightMargin, 
                            l_height - doc.bottomMargin - doc.topMargin, id='landscape_frame')

    doc.addPageTemplates([
        PageTemplate(id='PortraitPage', frames=[portrait_frame], pagesize=letter),
        PageTemplate(id='LandscapePage', frames=[landscape_frame], pagesize=landscape(letter)),
    ])
    
    elements = []
    styles = getSampleStyleSheet()
    font_name_bold = 'Helvetica-Bold'
    font_name = 'Helvetica'
    
    # Dynamic Sizing Logic
    def count_enabled_items(items):
        count = 0
        for item in items:
            if item.enabled:
                count += 1
                if item.children:
                    count += count_enabled_items(item.children)
        return count
    num_rows = count_enabled_items(st.session_state.template_items) + 2
    
    if num_rows <= 35:
        font_size, leading, header_font_size, header_leading, col_widths, header_padding, row_padding = 9, 11, 10, 13, [3.5*inch, 0.8*inch, 1.0*inch, 1.0*inch, 1.6*inch], 5, 3
    elif num_rows <= 45:
        font_size, leading, header_font_size, header_leading, col_widths, header_padding, row_padding = 8, 10, 9, 12, [3.4*inch, 0.7*inch, 1.0*inch, 1.0*inch, 1.3*inch], 4, 2
    else:
        font_size, leading, header_font_size, header_leading, col_widths, header_padding, row_padding = 7, 9, 8, 11, [3.3*inch, 0.7*inch, 1.0*inch, 1.0*inch, 1.2*inch], 3, 1

    # Paragraph Styles
    header_project_style = ParagraphStyle('hps', fontName=font_name_bold, fontSize=14)
    table_text_style = ParagraphStyle('tts', fontName=font_name, fontSize=font_size, leading=leading)
    table_bold_style = ParagraphStyle('tbs', fontName=font_name_bold, fontSize=font_size, leading=leading)
    table_bold_white_style = ParagraphStyle('tbws', fontName=font_name_bold, fontSize=font_size, leading=leading, textColor=colors.white)
    table_header_style_left = ParagraphStyle('thsl', fontName=font_name_bold, fontSize=header_font_size, leading=header_leading, textColor=colors.white)
    table_header_style_right = ParagraphStyle('thsr', parent=table_header_style_left, alignment=2)

    # Logo Handling
    logo = Image(io.BytesIO(company_logo_bytes), width=2.0*inch, height=1.0*inch, kind='proportional') if company_logo_bytes else Spacer(0,0)
    logo.hAlign = 'RIGHT'
    client_logo = Image(io.BytesIO(client_logo_bytes), width=2.0*inch, height=1.0*inch, kind='proportional') if client_logo_bytes else Spacer(0,0)
    client_logo.hAlign = 'CENTER'

    header_table = Table([[Paragraph(f"<font color='#991f2b'>{st.session_state.company_name}<br/>{st.session_state.project_name}</font>", header_project_style), client_logo, logo]], colWidths=[3.0*inch, 2.9*inch, 2.0*inch], style=[('VALIGN', (0,0), (-1,-1), 'MIDDLE')])
    elements.extend([header_table, Spacer(1, 0.2*inch)])
    
    # Table Data Build
    all_table_data = []
    table_header_row_formatted = [
        Paragraph('Project Milestones', table_header_style_left),
        Paragraph('Days', table_header_style_left), Paragraph('Start', table_header_style_left),
        Paragraph('Finish', table_header_style_left), Paragraph('Price', table_header_style_right)
    ]
    all_table_data.append(table_header_row_formatted)

    total_price = sum(i.price for i in st.session_state.template_items if i.enabled and i.indent_level == 0)
    
    all_enabled_items = [i for i in st.session_state.item_id_map.values() if i.enabled]
    valid_dates = [datetime.strptime(dt, "%m/%d/%y") for i in all_enabled_items for dt in (i.start_date, i.end_date) if dt]
    earliest_start, latest_end = (min(valid_dates).strftime("%m/%d/%y") if valid_dates else "", max(valid_dates).strftime("%m/%d/%y") if valid_dates else "")
    total_duration = sum(1 for d in range((datetime.strptime(latest_end, "%m/%d/%y") - datetime.strptime(earliest_start, "%m/%d/%y")).days + 1) if (datetime.strptime(earliest_start, "%m/%d/%y") + timedelta(days=d)).weekday() < 5) if earliest_start and latest_end else 0

    summary_row_formatted = [
        Paragraph(f"<b>{st.session_state.project_name}</b>", table_bold_white_style),
        Paragraph(str(total_duration), table_bold_white_style), Paragraph(earliest_start, table_bold_white_style),
        Paragraph(latest_end, table_bold_white_style), Paragraph(f"${total_price:,}", ParagraphStyle('sp', parent=table_bold_white_style, alignment=2)),
    ]
    all_table_data.append(summary_row_formatted)
    
    def build_table_rows_recursive(items):
        for item in items:
            if item.enabled:
                style = table_bold_white_style if item.is_milestone and item.indent_level == 0 else table_bold_style if item.is_milestone else table_text_style
                price_style = ParagraphStyle('ps', parent=style, alignment=2)
                name_text = f"{'&nbsp;' * 6 * item.indent_level}{item.name}"
                if item.is_milestone: name_text = f"<b>{name_text}</b>"
                
                row_data = [
                    Paragraph(name_text, style), Paragraph(str(item.duration), style),
                    Paragraph(item.start_date, style), Paragraph(item.end_date, style),
                    Paragraph(f"${item.price:,}" if item.price > 0 else ("$0" if item.is_milestone else ""), price_style),
                ]
                all_table_data.append(row_data)
                if item.children: build_table_rows_recursive(item.children)
    
    build_table_rows_recursive(st.session_state.template_items)
    
    full_table = Table(all_table_data, colWidths=col_widths, repeatRows=1)
    
    # Table Styling
    table_style_commands = [
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('TOPPADDING', (0,0), (-1,-1), row_padding), ('BOTTOMPADDING', (0,0), (-1,-1), row_padding),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#991f2b")), ('LINEBELOW', (0,0), (-1,0), 0.5, colors.black),
        ('BACKGROUND', (0,1), (-1,1), colors.black), ('LINEBELOW', (0,1), (-1,1), 0.5, colors.black),
        ('BOX', (0,0), (-1,-1), 1, colors.black), ('TOPPADDING', (0,0), (-1,0), header_padding), ('BOTTOMPADDING', (0,0), (-1,0), header_padding)
    ]
    
    row_idx_offset = 2
    def find_and_style_milestones(items, current_row_idx):
        for item in items:
            if item.enabled:
                if item.is_milestone:
                    bg_color = colors.HexColor("#991f2b") if item.indent_level == 0 else colors.HexColor("#D3D3D3")
                    table_style_commands.append(('BACKGROUND', (0, current_row_idx), (-1, current_row_idx), bg_color))
                current_row_idx += 1
                if item.children:
                    current_row_idx = find_and_style_milestones(item.children, current_row_idx)
        return current_row_idx

    find_and_style_milestones(st.session_state.template_items, row_idx_offset)
    
    full_table.setStyle(TableStyle(table_style_commands))
    elements.append(full_table)
    
    if st.session_state.include_gantt:
        gantt_chart_buffer = create_gantt_chart_image()
        if gantt_chart_buffer:
            elements.extend([NextPageTemplate('LandscapePage'), PageBreak()])
            elements.append(Paragraph("Project Schedule", ParagraphStyle('gt', parent=styles['h2'], alignment=1)))
            elements.append(Image(gantt_chart_buffer, width=9*inch, height=6.5*inch, kind='proportional'))

    doc.build(elements)
    buffer.seek(0)
    return buffer

# --- Streamlit UI ---
st.title("🏗️ Castillo Engineering: Proposal Generator")

# Load default template if empty
if not st.session_state.template_items:
    st.session_state.template_items = create_template_structure()
    st.session_state.item_id_map = build_id_map(st.session_state.template_items)
    # Initially expand all items
    st.session_state.expanded_ids = set(st.session_state.item_id_map.keys())

# --- Header Inputs ---
st.markdown("### 📋 Project Settings")
c1, c2, c3 = st.columns(3)
st.session_state.project_name = c1.text_input("Project Name", st.session_state.project_name)
st.session_state.company_name = c2.text_input("Company Name", st.session_state.company_name)
st.session_state.project_start_date = c3.text_input("Project Start Date", st.session_state.project_start_date)

with st.expander("📎 Logo & File Settings"):
    c1, c2 = st.columns(2)
    company_logo_file = c1.file_uploader("Upload Company Logo", type=['png', 'jpg', 'jpeg'])
    if company_logo_file: st.session_state.logo_bytes = company_logo_file.read()
    
    client_logo_file = c2.file_uploader("Upload Client Logo", type=['png', 'jpg', 'jpeg'])
    if client_logo_file: st.session_state.client_logo_bytes = client_logo_file.read()

    c1, c2 = st.columns(2)
    # Save Template
    template_json = json.dumps({'items': [i.to_dict() for i in st.session_state.template_items]}, indent=2)
    c1.download_button("💾 Save Template", template_json, "proposal_template.json", "application/json")

    # Load Template
    uploaded_file = c2.file_uploader("Load Template", type=['json'])
    if uploaded_file:
        data = json.load(uploaded_file)
        st.session_state.template_items = [ProposalItem.from_dict(d) for d in data['items']]
        st.session_state.item_id_map = build_id_map(st.session_state.template_items)
        st.session_state.expanded_ids = set(st.session_state.item_id_map.keys())
        st.rerun()

st.divider()

# --- Action Toolbar ---
st.markdown("### 🛠️ Actions")
cols = st.columns(6)
if cols[0].button("➕ Add Item", use_container_width=True, help="Add a new task or milestone"):
    st.session_state.show_add_dialog = not st.session_state.show_add_dialog
    st.session_state.show_predecessor_dialog = False

if cols[1].button("🗑️ Delete Selected", use_container_width=True, help="Delete the currently selected item"):
    if st.session_state.selected_item_id and st.session_state.selected_item_id in st.session_state.item_id_map:
        item_to_delete = st.session_state.item_id_map[st.session_state.selected_item_id]
        parent = item_to_delete.parent
        if parent:
            parent.children.remove(item_to_delete)
        else:
            st.session_state.template_items.remove(item_to_delete)
        st.session_state.item_id_map = build_id_map(st.session_state.template_items)
        st.session_state.selected_item_id = None
        st.success(f"Deleted '{item_to_delete.name}'")
        st.rerun()
    else:
        st.warning("Please select an item to delete.")

if cols[2].button("🔗 Set Link", use_container_width=True, help="Set predecessor for the selected item"):
    if st.session_state.selected_item_id:
        st.session_state.show_predecessor_dialog = not st.session_state.show_predecessor_dialog
        st.session_state.show_add_dialog = False
    else:
        st.warning("Please select an item to set a link for.")

if cols[3].button("📅 Calculate Dates", use_container_width=True, help="Recalculate all dates"):
    calculate_all_dates()
    st.rerun()

if cols[4].button("🧹 Clear Prices", use_container_width=True, help="Reset all prices to zero"):
    for item in st.session_state.item_id_map.values(): item.price = 0
    calculate_all_dates() # Recalculate totals
    st.rerun()

st.session_state.include_gantt = cols[5].checkbox("Include Gantt Chart", value=st.session_state.include_gantt, help="Add a Gantt chart page to the PDF")


# --- Inline Forms for Adding/Editing ---
if st.session_state.show_add_dialog:
    with st.form("add_item_form"):
        st.subheader("Add New Item")
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Name")
        duration = c2.number_input("Duration (days)", min_value=0, step=1)
        price = c3.number_input("Price ($)", min_value=0, step=1000)
        is_milestone = st.checkbox("Is a Milestone (Section Header)")
        
        selected_item_name = "Project Root"
        if st.session_state.selected_item_id and st.session_state.selected_item_id in st.session_state.item_id_map:
            selected_item_name = st.session_state.item_id_map[st.session_state.selected_item_id].name
        st.info(f"Will be added under: **{selected_item_name}**")
        
        submitted = st.form_submit_button("Add Item")
        if submitted:
            parent = st.session_state.item_id_map.get(st.session_state.selected_item_id)
            indent = parent.indent_level + 1 if parent else 0
            new_item = ProposalItem(name, duration, price, is_milestone=is_milestone, indent_level=indent, parent=parent)
            if parent: parent.children.append(new_item)
            else: st.session_state.template_items.append(new_item)
            st.session_state.item_id_map = build_id_map(st.session_state.template_items)
            st.session_state.show_add_dialog = False
            st.rerun()

if st.session_state.show_predecessor_dialog and st.session_state.selected_item_id:
    item_to_edit = st.session_state.item_id_map.get(st.session_state.selected_item_id)
    if item_to_edit and not item_to_edit.is_milestone:
        with st.form("predecessor_form"):
            st.subheader(f"Edit Link for: {item_to_edit.name}")
            possible_preds = {i.name: i.id for i in st.session_state.item_id_map.values() if not i.is_milestone and i.id != item_to_edit.id}
            pred_names = ["None"] + list(possible_preds.keys())
            current_pred_index = 0
            if item_to_edit.predecessor_id and item_to_edit.predecessor_id in st.session_state.item_id_map:
                pred_name_to_find = st.session_state.item_id_map[item_to_edit.predecessor_id].name
                if pred_name_to_find in pred_names:
                    current_pred_index = pred_names.index(pred_name_to_find)

            c1, c2, c3 = st.columns(3)
            pred_name = c1.selectbox("Predecessor Task", pred_names, index=current_pred_index)
            pred_type = c2.selectbox("Type", ['FS', 'SS', 'FF', 'SF'], index=['FS', 'SS', 'FF', 'SF'].index(item_to_edit.predecessor_type))
            pred_lag = c3.number_input("Lag (days)", value=item_to_edit.lag)

            submitted = st.form_submit_button("Save Link")
            if submitted:
                item_to_edit.predecessor_id = possible_preds.get(pred_name)
                item_to_edit.predecessor_type = pred_type
                item_to_edit.lag = pred_lag
                st.session_state.show_predecessor_dialog = False
                st.rerun()

# --- Main Data Grid ---
st.markdown("### 📊 Project Tasks")
if st.session_state.selected_item_id and st.session_state.selected_item_id in st.session_state.item_id_map:
    name = st.session_state.item_id_map.get(st.session_state.selected_item_id).name
    st.info(f"**Selected:** {name} (Click a row to select, click a name with ▶ to expand/collapse)")

grid_df = flatten_items_to_dataframe(st.session_state.template_items, st.session_state.expanded_ids)
gb = GridOptionsBuilder.from_dataframe(grid_df)
gb.configure_column("name", header_name="Task / Milestone", width=400, cellStyle={'textAlign': 'left'})
gb.configure_column("duration", header_name="Days", width=80, editable=True, type=["numericColumn"])
gb.configure_column("price", header_name="Price ($)", width=120, editable=True, type=["numericColumn"], valueFormatter="data.price.toLocaleString()")
gb.configure_column("start_date", header_name="Start", width=110, editable=True)
gb.configure_column("end_date", header_name="Finish", width=110, editable=False)
gb.configure_column("predecessor", header_name="Predecessor", width=180, editable=False)
gb.configure_column("type", header_name="Type", width=80, editable=True, cellEditor='agSelectCellEditor', cellEditorParams={'values': ['FS', 'SS', 'FF', 'SF']})
gb.configure_column("enabled", header_name="On", width=70, editable=True, cellRenderer=JsCode("params => params.value ? '✅' : '❌'"))
gb.configure_column("id", hide=True)
gb.configure_column("is_milestone", hide=True)
gb.configure_column("has_children", hide=True)
gb.configure_column("parent_id", hide=True)
gb.configure_column("indent_level", hide=True)

gb.configure_selection('single', use_checkbox=False)
gb.configure_grid_options(rowDragManaged=True, animateRows=True)
grid_options = gb.build()

grid_response = AgGrid(
    grid_df,
    gridOptions=grid_options,
    data_return_mode=DataReturnMode.AS_INPUT,
    update_mode=GridUpdateMode.MODEL_CHANGED | GridUpdateMode.VALUE_CHANGED,
    height=600,
    allow_unsafe_jscode=True,
    enable_enterprise_modules=False, # Disable enterprise modules
    key='proposal_grid'
)

# --- Process Grid Interactions ---
updated_df = pd.DataFrame(grid_response['data'])
data_was_changed = False
event_was_triggered = False

# 1. Check for structural changes (drag-and-drop)
if not grid_df.empty and not updated_df.empty and not grid_df['id'].equals(updated_df['id']):
    st.session_state.template_items = rebuild_tree_from_reordered_df(updated_df)
    st.session_state.item_id_map = build_id_map(st.session_state.template_items)
    data_was_changed = True
else:
    # 2. Check for cell value changes.
    for _, row in updated_df.iterrows():
        item = st.session_state.item_id_map.get(row['id'])
        if item:
            if (item.duration != row['duration'] or item.price != row['price'] or
                item.start_date != row['start_date'] or item.enabled != row['enabled'] or
                item.predecessor_type != row['type']):
                data_was_changed = True
            
            item.duration = int(row['duration']) if pd.notna(row['duration']) else 0
            item.price = int(row['price']) if pd.notna(row['price']) else 0
            item.start_date = row['start_date']
            item.enabled = row['enabled']
            item.predecessor_type = row['type']

# 3. Handle interactive events like clicks for expand/collapse
cell_clicked_data = grid_response.get('cellClicked')
if cell_clicked_data:
    event_was_triggered = True
    st.session_state.selected_item_id = cell_clicked_data['data']['id']
    
    if cell_clicked_data['colId'] == 'name' and cell_clicked_data['data']['has_children']:
        item_id = cell_clicked_data['data']['id']
        if item_id in st.session_state.expanded_ids:
            st.session_state.expanded_ids.remove(item_id)
        else:
            st.session_state.expanded_ids.add(item_id)

# 4. Rerun the app if any change was detected
if data_was_changed or event_was_triggered:
    st.rerun()

# --- PDF Generation Button ---
st.divider()
if st.button("📄 Generate PDF Proposal", type="primary", use_container_width=True):
    with st.spinner("Generating PDF... This may take a moment."):
        try:
            pdf_buffer = create_pdf(
                company_logo_bytes=st.session_state.logo_bytes,
                client_logo_bytes=st.session_state.client_logo_bytes
            )
            fname = f"{st.session_state.project_name.replace(' ', '_')}_Proposal.pdf"
            st.download_button("📥 Download PDF", pdf_buffer, fname, "application/pdf", use_container_width=True, key="pdf_download")
        except Exception as e:
            st.error(f"Failed to generate PDF: {e}")
