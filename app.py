import streamlit as st
import pandas as pd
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
import base64
from PIL import Image as PILImage
import tempfile

# Set page config
st.set_page_config(
    page_title="Castillo Engineering Proposal Generator",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'initialized' not in st.session_state:
    st.session_state.initialized = True
    st.session_state.template_items = []
    st.session_state.project_name = "Sample Project"
    st.session_state.company_name = "Sample Company LLC"
    st.session_state.project_start_date = "08/11/25"
    st.session_state.logo_path = None
    st.session_state.client_logo_path = None
    st.session_state.include_gantt = False
    st.session_state.item_id_map = {}
    st.session_state.editing_item = None
    st.session_state.show_add_dialog = False
    st.session_state.selected_parent_id = None

class ProposalItem:
    """Represents a single task or milestone in the project."""
    def __init__(self, name, duration=0, price=0, start_date="", is_milestone=False, indent_level=0):
        self.name = name
        self.duration = duration
        self.price = price
        self.start_date = start_date
        self.end_date = ""
        self.is_milestone = is_milestone
        self.indent_level = indent_level
        self.enabled = True
        self.children = []
        self.parent = None
        self.id = str(uuid.uuid4())
        self.predecessor_id = None
        self.predecessor_type = 'FS'
        self.lag = 0

    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return {
            'name': self.name,
            'duration': self.duration,
            'price': self.price,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'is_milestone': self.is_milestone,
            'indent_level': self.indent_level,
            'enabled': self.enabled,
            'id': self.id,
            'predecessor_id': self.predecessor_id,
            'predecessor_type': self.predecessor_type,
            'lag': self.lag,
            'children': [child.to_dict() for child in self.children]
        }

    @classmethod
    def from_dict(cls, data):
        """Create ProposalItem from dictionary."""
        item = cls(
            data['name'],
            math.ceil(float(data.get('duration', 0))),
            data.get('price', 0),
            data.get('start_date', ''),
            data.get('is_milestone', False),
            data.get('indent_level', 0)
        )
        item.end_date = data.get('end_date', '')
        item.enabled = data.get('enabled', True)
        item.id = data.get('id', str(uuid.uuid4()))
        item.predecessor_id = data.get('predecessor_id')
        item.predecessor_type = data.get('predecessor_type', 'FS')
        item.lag = data.get('lag', 0)
        item.children = [ProposalItem.from_dict(child_data) for child_data in data.get('children', [])]
        for child in item.children:
            child.parent = item
        return item

def create_template_structure():
    """Create the default template structure with sequential predecessors."""
    items = []
    all_tasks = []

    def collect_all_tasks(item_list):
        for item in item_list:
            if not item.is_milestone:
                all_tasks.append(item)
            if item.children:
                collect_all_tasks(item.children)

    # Project Initiation
    proj_init = ProposalItem("Project Initiation", 0, 0, "", True, 0)
    proj_init.children = [
        ProposalItem("Deposit & Contract Signed", 0, 0, "", False, 1),
        ProposalItem("Notice to Proceed", 0, 0, "", False, 1),
        ProposalItem("Civil Start - Civil Due Diligence", 1, 0, "", False, 1),
        ProposalItem("Electrical Start - Electrical Due Diligence", 1, 0, "", False, 1),
    ]
    items.append(proj_init)

    # Civil Engineering
    civil_eng = ProposalItem("Civil Engineering", 0, 0, "", True, 0)
    design_30_civil = ProposalItem("30% Design", 0, 0, "", True, 1)
    design_30_civil.children = [
        ProposalItem("30% - Planset/ Basis of Design", 20, 20000, "", False, 2),
        ProposalItem("Pre-Development Hydrology Study", 10, 10000, "", False, 2),
        ProposalItem("Client Review", 10, 0, "", False, 2),
    ]
    design_60_civil = ProposalItem("60% Design", 0, 0, "", True, 1)
    design_60_civil.children = [
        ProposalItem("60% - Planset", 25, 110000, "", False, 2),
        ProposalItem("Stormwater Pollution Prevention Plan", 10, 6000, "", False, 2),
        ProposalItem("Post-Development Hydrology Study", 10, 15000, "", False, 2),
        ProposalItem("Stormwater Management Report", 15, 12000, "", False, 2),
        ProposalItem("Client Review", 10, 0, "", False, 2),
    ]
    design_90_civil = ProposalItem("90% Design", 0, 0, "", True, 1)
    design_90_civil.children = [
        ProposalItem("90% - Planset", 5, 35000, "", False, 2),
        ProposalItem("Client Review", 10, 0, "", False, 2),
    ]
    ifc_design_civil = ProposalItem("IFC Design", 0, 0, "", True, 1)
    ifc_design_civil.children = [ProposalItem("IFC - Planset", 15, 56500, "", False, 2)]
    Studies_update = ProposalItem("Studies Updates", 5, 6500, "", True, 1)
    Studies_update.children = [
        ProposalItem("Stormwater Pollution Prevention Plan", 5, 1000, "", False, 2),
        ProposalItem("Post-Development Hydrology Study", 5, 2500, "", False, 2),
        ProposalItem("Stormwater Management Report", 5, 3000, "", False, 2),
    ]
    civil_eng.children = [design_30_civil, design_60_civil, design_90_civil, ifc_design_civil, Studies_update]
    items.append(civil_eng)

    # Electrical Engineering
    elec_eng = ProposalItem("Electrical Engineering", 0, 0, "", True, 0)
    design_30_elec = ProposalItem("30% Design", 0, 0, "", True, 1)
    design_30_elec.children = [
        ProposalItem("30% - Planset/Basis of Design", 11, 40000, "", False, 2),
        ProposalItem("Reactive Power Study", 6, 18500, "", False, 2),
        ProposalItem("MV - Short Circuit Study", 5, 6500, "", False, 2),
        ProposalItem("SAM Model", 3, 5000, "", False, 2),
        ProposalItem("PV SYST", 3, 5000, "", False, 2),
        ProposalItem("Client Review", 10, 0, "", False, 2),
    ]
    design_60_elec = ProposalItem("60% Design", 0, 0, "", True, 1)
    design_60_elec.children = [
        ProposalItem("60% - Planset", 14, 80000, "", False, 2),
        ProposalItem("DC - Short Circuit Study", 3, 6500, "", False, 2),
        ProposalItem("Under Ground Cable Thermal Study", 8, 10000, "", False, 2),
        ProposalItem("Grounding Study", 8, 13000, "", False, 2),
        ProposalItem("Client Review", 10, 0, "", False, 2),
    ]
    design_90_elec = ProposalItem("90% Design", 0, 0, "", True, 1)
    design_90_elec.children = [
        ProposalItem("90% - Planset", 13, 63500, "", False, 2),
        ProposalItem("Load Flow Study", 2, 13000, "", False, 2),
        ProposalItem("Coordination Study", 2, 9500, "", False, 2),
        ProposalItem("Arc Flash Study", 5, 13000, "", False, 2),
        ProposalItem("Client Review", 10, 0, "", False, 2),
    ]
    ifc_design_elec = ProposalItem("IFC Design", 0, 0, "", True, 1)
    ifc_design_elec.children = [
        ProposalItem("IFC - Planset", 10, 13000, "", False, 2),
    ]
    elec_eng.children = [design_30_elec, design_60_elec, design_90_elec, ifc_design_elec]
    items.append(elec_eng)

    # Structural Engineering
    struct_eng = ProposalItem("Structural Engineering", 0, 0, "", True, 0)
    struct_eng.children = [
        ProposalItem("Structural Engineering (Except racking foundation design)", 10, 25000, "", False, 1),
    ]
    items.append(struct_eng)

    # Project Closeout
    closeout = ProposalItem("Project Closeout", 0, 0, "", True, 0)
    items.append(closeout)

    # Set parent relationships
    def set_parents(item_list):
        for item in item_list:
            for child in item.children:
                child.parent = item
                if child.children:
                    set_parents(child.children)
    set_parents(items)
    
    # Set default sequential predecessors
    collect_all_tasks(items)
    for i in range(1, len(all_tasks)):
        all_tasks[i].predecessor_id = all_tasks[i-1].id

    return items

def build_id_map(items):
    """Build a map of item IDs to items."""
    id_map = {}
    def traverse(item_list):
        for item in item_list:
            id_map[item.id] = item
            if item.children:
                traverse(item.children)
    traverse(items)
    return id_map

def render_item_tree(items, level=0):
    """Render items in a tree-like structure with editing capabilities."""
    for idx, item in enumerate(items):
        indent = "&nbsp;" * (level * 8)
        
        # Create columns for the item display
        col1, col2, col3, col4, col5, col6, col7, col8 = st.columns([3, 1, 1, 1, 1, 1, 0.5, 0.5])
        
        # Style based on item type
        if item.is_milestone and level == 0:
            name_html = f"<b style='color: #991f2b;'>{indent}{item.name}</b>"
        elif item.is_milestone:
            name_html = f"<b>{indent}{item.name}</b>"
        else:
            name_html = f"{indent}{item.name}"
        
        with col1:
            st.markdown(name_html, unsafe_allow_html=True)
        
        with col2:
            if not item.is_milestone:
                duration_key = f"dur_{item.id}"
                new_duration = st.number_input("", value=item.duration, min_value=0, step=1, 
                                              key=duration_key, label_visibility="collapsed")
                item.duration = math.ceil(new_duration)
            else:
                st.text(f"{item.duration}")
        
        with col3:
            if not item.is_milestone:
                price_key = f"price_{item.id}"
                new_price = st.number_input("", value=item.price, min_value=0, step=1000,
                                           key=price_key, label_visibility="collapsed")
                item.price = int(new_price)
            else:
                st.text(f"${item.price:,}")
        
        with col4:
            st.text(item.start_date)
        
        with col5:
            st.text(item.end_date)
        
        with col6:
            # Predecessor info
            pred_text = ""
            if item.predecessor_id and item.predecessor_id in st.session_state.item_id_map:
                pred_item = st.session_state.item_id_map[item.predecessor_id]
                lag_str = f"+{item.lag}" if item.lag > 0 else f"{item.lag}" if item.lag < 0 else ""
                pred_text = f"{pred_item.name[:15]}{lag_str}"
            st.text(pred_text)
        
        with col7:
            enabled_key = f"enabled_{item.id}"
            item.enabled = st.checkbox("", value=item.enabled, key=enabled_key, label_visibility="collapsed")
        
        with col8:
            if st.button("✏️", key=f"edit_{item.id}", help="Edit predecessor"):
                st.session_state.editing_item = item.id
                st.rerun()
        
        # Render children recursively
        if item.children:
            render_item_tree(item.children, level + 1)

def add_business_days(start_date_str, days_to_add):
    """Adds or subtracts business days from a given date string."""
    if not start_date_str:
        return ""
    try:
        current_date = datetime.strptime(start_date_str, "%m/%d/%y")
    except ValueError:
        return ""

    step = timedelta(days=1) if days_to_add >= 0 else timedelta(days=-1)
    days_counted = 0
    
    days_to_add = int(days_to_add)
    if days_to_add > 0:
        days_to_add -= 1

    while current_date.weekday() >= 5:
        current_date += timedelta(days=1)

    while days_counted < abs(days_to_add):
        current_date += step
        if current_date.weekday() < 5:
            days_counted += 1
    
    while current_date.weekday() >= 5:
        current_date += step

    return current_date.strftime("%m/%d/%y")

def calculate_all_dates():
    """Calculate all dates based on dependencies and durations using topological sort."""
    all_tasks = [item for item in st.session_state.item_id_map.values() 
                 if item.enabled and not item.is_milestone]

    graph = {item.id: [] for item in all_tasks}
    in_degree = {item.id: 0 for item in all_tasks}
    
    for item in all_tasks:
        if item.predecessor_id and item.predecessor_id in st.session_state.item_id_map:
            pred = st.session_state.item_id_map[item.predecessor_id]
            if pred.enabled:
                graph[item.predecessor_id].append(item.id)
                in_degree[item.id] += 1

    queue = [item_id for item_id in in_degree if in_degree[item_id] == 0]
    sorted_order = []
    
    while queue:
        u_id = queue.pop(0)
        sorted_order.append(u_id)
        for v_id in graph.get(u_id, []):
            in_degree[v_id] -= 1
            if in_degree[v_id] == 0:
                queue.append(v_id)

    if len(sorted_order) != len(all_tasks):
        st.error("A circular dependency was detected. Please fix the predecessors and try again.")
        return False

    project_start = st.session_state.project_start_date
    
    for item_id in sorted_order:
        item = st.session_state.item_id_map[item_id]
        pred_item = st.session_state.item_id_map.get(item.predecessor_id) if item.predecessor_id else None

        if pred_item and pred_item.enabled and pred_item.end_date:
            if item.predecessor_type == 'FS':
                item.start_date = add_business_days(pred_item.end_date, item.lag + 1)
            elif item.predecessor_type == 'SS':
                item.start_date = add_business_days(pred_item.start_date, item.lag)
            elif item.predecessor_type == 'FF':
                finish_date = add_business_days(pred_item.end_date, item.lag)
                item.start_date = add_business_days(finish_date, -item.duration + 1)
            elif item.predecessor_type == 'SF':
                finish_date = add_business_days(pred_item.start_date, item.lag)
                item.start_date = add_business_days(finish_date, -item.duration + 1)
        else:
            item.start_date = item.start_date or project_start
        
        item.end_date = add_business_days(item.start_date, item.duration)

    # Calculate milestone rollup
    def calculate_milestone_rollup(items):
        for item in items:
            if item.enabled and item.is_milestone and item.children:
                calculate_milestone_rollup(item.children)
                enabled_children = [c for c in item.children if c.enabled]
                if enabled_children:
                    valid_starts = [datetime.strptime(c.start_date, "%m/%d/%y") 
                                  for c in enabled_children if c.start_date]
                    valid_ends = [datetime.strptime(c.end_date, "%m/%d/%y") 
                                for c in enabled_children if c.end_date]
                    if valid_starts:
                        item.start_date = min(valid_starts).strftime("%m/%d/%y")
                    if valid_ends:
                        item.end_date = max(valid_ends).strftime("%m/%d/%y")
                    item.duration = sum(c.duration for c in enabled_children)
                    item.price = sum(c.price for c in enabled_children)
    
    calculate_milestone_rollup(st.session_state.template_items)
    return True

def create_gantt_chart_image():
    """Generates a Gantt chart and returns it as an in-memory image buffer."""
    tasks = []
    
    def collect_tasks(items, parent_name=""):
        for item in items:
            if item.enabled:
                if not item.is_milestone and item.start_date and item.end_date and item.duration > 0:
                    try:
                        start = datetime.strptime(item.start_date, "%m/%d/%y")
                        end = datetime.strptime(item.end_date, "%m/%d/%y")
                        tasks.append({
                            "name": f"{' ' * item.indent_level * 2}{item.name}", 
                            "start": start, 
                            "end": end + timedelta(days=1)
                        })
                    except ValueError:
                        continue
                collect_tasks(item.children, item.name if item.indent_level == 0 else parent_name)
    
    collect_tasks(st.session_state.template_items)
    
    if not tasks:
        return None

    tasks.sort(key=lambda x: x["start"])
    
    fig, ax = plt.subplots(figsize=(10.5, 7.5))
    y_labels = [task["name"] for task in tasks]
    
    for i, task in enumerate(tasks):
        start_date = mdates.date2num(task["start"])
        end_date = mdates.date2num(task["end"])
        duration = end_date - start_date
        ax.barh(i, duration, left=start_date, height=0.6, align='center', 
                color='#991f2b', edgecolor='black')

    ax.set_yticks(range(len(y_labels)))
    ax.set_yticklabels(y_labels, fontsize=8, fontfamily='sans-serif')
    ax.invert_yaxis()

    ax.set_xlabel('Date', fontsize=11, fontfamily='sans-serif')
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    ax.xaxis.set_minor_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    
    ax.grid(True, which='major', axis='x', linestyle='-', color='gray', linewidth=0.7)
    ax.grid(True, which='minor', axis='x', linestyle='--', color='lightgray', linewidth=0.5)

    if tasks:
        min_date = min(task['start'] for task in tasks)
        max_date = max(task['end'] for task in tasks)
        date_padding = timedelta(days=15)
        ax.set_xlim(min_date - date_padding, max_date + date_padding)

    fig.autofmt_xdate(rotation=45, ha='right')
    fig.subplots_adjust(left=0.3, right=0.95, top=0.95, bottom=0.15)
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=300)
    plt.close(fig)
    buf.seek(0)
    return buf

def create_pdf(company_logo_bytes=None, client_logo_bytes=None):
    """Create the multi-page PDF document."""
    buffer = io.BytesIO()
    
    font_name = 'Helvetica'
    font_name_bold = 'Helvetica-Bold'
    
    doc = BaseDocTemplate(buffer, topMargin=0.5*inch, bottomMargin=0.4*inch, 
                          leftMargin=0.3*inch, rightMargin=0.3*inch)
    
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
    
    # Count rows for dynamic sizing
    def count_enabled_items(items):
        count = 0
        for item in items:
            if item.enabled:
                count += 1
                if item.children:
                    count += count_enabled_items(item.children)
        return count

    num_rows = count_enabled_items(st.session_state.template_items) + 2

    # Dynamic sizing
    if num_rows <= 35:
        font_size = 9
        leading = 11
        header_font_size = 10
        header_leading = 13
        col_widths = [3.5*inch, 0.8*inch, 1.0*inch, 1.0*inch, 1.6*inch]
        header_padding = 5
        row_padding = 3
    elif num_rows <= 45:
        font_size = 8
        leading = 10
        header_font_size = 9
        header_leading = 12
        col_widths = [3.4*inch, 0.7*inch, 1.0*inch, 1.0*inch, 1.3*inch]
        header_padding = 4
        row_padding = 2
    else:
        font_size = 7
        leading = 9
        header_font_size = 8
        header_leading = 11
        col_widths = [3.3*inch, 0.7*inch, 1.0*inch, 1.0*inch, 1.2*inch]
        header_padding = 3
        row_padding = 1

    # Styles
    header_project_style = ParagraphStyle('header_project_style', parent=styles['Normal'], 
                                         fontName=font_name_bold, fontSize=14, alignment=0)
    table_text_style = ParagraphStyle('table_text_style', parent=styles['Normal'], 
                                     fontName=font_name, fontSize=font_size, leading=leading, alignment=0)
    table_bold_style = ParagraphStyle('table_bold_style', parent=styles['Normal'], 
                                     fontName=font_name_bold, fontSize=font_size, leading=leading, alignment=0)
    table_bold_white_style = ParagraphStyle('table_bold_white_style', parent=styles['Normal'], 
                                           fontName=font_name_bold, fontSize=font_size, 
                                           leading=leading, textColor=colors.white, alignment=0)
    table_header_style_left = ParagraphStyle('table_header_style_left', parent=styles['Normal'], 
                                            fontName=font_name_bold, fontSize=header_font_size, 
                                            leading=header_leading, alignment=0, textColor=colors.white)
    table_header_style_right = ParagraphStyle('table_header_style_right', parent=table_header_style_left, 
                                             alignment=2)

    # Logos
    logo = None
    if company_logo_bytes:
        try:
            temp_logo = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
            temp_logo.write(company_logo_bytes)
            temp_logo.close()
            logo = Image(temp_logo.name, width=2.0*inch, height=1.0*inch, kind='proportional')
            logo.hAlign = 'RIGHT'
            os.unlink(temp_logo.name)
        except Exception as e:
            st.error(f"Error processing company logo: {e}")

    client_logo = None
    if client_logo_bytes:
        try:
            temp_client = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
            temp_client.write(client_logo_bytes)
            temp_client.close()
            client_logo = Image(temp_client.name, width=2.0*inch, height=1.0*inch, kind='proportional')
            client_logo.hAlign = 'CENTER'
            os.unlink(temp_client.name)
        except Exception as e:
            st.error(f"Error processing client logo: {e}")
    
    if not client_logo:
        client_logo = Paragraph("", ParagraphStyle('placeholder', alignment=1))
    if not logo:
        logo = Paragraph("", ParagraphStyle('placeholder', alignment=2))

    # Header
    header_left_text = f"<font color='#991f2b'>{st.session_state.company_name}<br/>{st.session_state.project_name}</font>"
    header_left_para = Paragraph(header_left_text, header_project_style)
    
    header_table = Table([[header_left_para, client_logo, logo]], 
                         colWidths=[3.0*inch, 2.9*inch, 2.0*inch])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (1, 0), (1, 0), 'CENTER'),
        ('ALIGN', (2, 0), (2, 0), 'RIGHT'),
        ('TOPPADDING', (0, 0), (-1, -1), 15),
    ]))
    
    elements.append(header_table)
    elements.append(Spacer(1, 0.2*inch))

    # Table data
    all_table_data = []
    
    table_header_row_formatted = [
        Paragraph('Project Milestones', table_header_style_left),
        Paragraph('Days', table_header_style_left),
        Paragraph('Start', table_header_style_left),
        Paragraph('Finish', table_header_style_left),
        Paragraph('Price', table_header_style_right)
    ]
    all_table_data.append(table_header_row_formatted)

    # Calculate totals
    total_price = sum(item.price for item in st.session_state.template_items 
                     if item.enabled and item.indent_level == 0)
    valid_dates = [datetime.strptime(dt, "%m/%d/%y") 
                  for item in st.session_state.template_items if item.enabled 
                  for dt in (item.start_date, item.end_date) if dt]
    earliest_start = min(valid_dates).strftime("%m/%d/%y") if valid_dates else ""
    latest_end = max(valid_dates).strftime("%m/%d/%y") if valid_dates else ""
    
    total_duration = 0
    if earliest_start and latest_end:
        try:
            start_dt = datetime.strptime(earliest_start, "%m/%d/%y")
            end_dt = datetime.strptime(latest_end, "%m/%d/%y")
            total_duration = sum(1 for d in range((end_dt - start_dt).days + 1) 
                               if (start_dt + timedelta(days=d)).weekday() < 5)
        except ValueError:
            total_duration = 0

    summary_row_formatted = [
        Paragraph(f"<b>{st.session_state.project_name}</b>", table_bold_white_style),
        Paragraph(f"{total_duration}", table_bold_white_style),
        Paragraph(earliest_start, table_bold_white_style),
        Paragraph(latest_end, table_bold_white_style),
        Paragraph(f"${total_price:,}", ParagraphStyle('summary_price', 
                                                      parent=table_bold_white_style, alignment=2)),
    ]
    all_table_data.append(summary_row_formatted)

    # Build table rows
    def build_table_rows_recursive(items):
        for item in items:
            if item.enabled:
                is_main_milestone = item.is_milestone and item.indent_level == 0
                
                if is_main_milestone:
                    current_style = table_bold_white_style
                elif item.is_milestone:
                    current_style = table_bold_style
                else:
                    current_style = table_text_style

                price_style = ParagraphStyle('price_style', parent=current_style, alignment=2)

                if is_main_milestone:
                    name_text = f"<b>{'&nbsp;' * 4 * item.indent_level}{item.name}</b>"
                    name_para_style = ParagraphStyle('main_milestone_name', parent=table_bold_white_style)
                elif item.is_milestone:
                    name_text = f"<b>{'&nbsp;' * 4 * item.indent_level}{item.name}</b>"
                    name_para_style = ParagraphStyle('sub_milestone_name', parent=table_bold_style)
                else:
                    name_text = f"{'&nbsp;' * 4 * item.indent_level}{item.name}"
                    name_para_style = current_style

                name_para = Paragraph(name_text, name_para_style)

                row_data = [
                    name_para,
                    Paragraph(f"{item.duration}", current_style),
                    Paragraph(item.start_date, current_style),
                    Paragraph(item.end_date, current_style),
                    Paragraph(f"${item.price:,}" if item.price > 0 else ("$0" if item.is_milestone else ""), 
                            price_style),
                ]
                all_table_data.append(row_data)
                
                if item.children:
                    build_table_rows_recursive(item.children)
    
    build_table_rows_recursive(st.session_state.template_items)

    full_table = Table(all_table_data, colWidths=col_widths, repeatRows=1)
    
    table_style_commands = [
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,0), header_padding),
        ('BOTTOMPADDING', (0,0), (-1,0), header_padding),
        ('TOPPADDING', (0,1), (-1,-1), row_padding),
        ('BOTTOMPADDING', (0,1), (-1,-1), row_padding),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#991f2b")),
        ('LINEBELOW', (0, 0), (-1, 0), 0.5, colors.black),
        ('BACKGROUND', (0, 1), (-1, 1), colors.black),
        ('LINEBELOW', (0, 1), (-1, 1), 0.5, colors.black),
        ('BOX', (0, 0), (-1, -1), 1, colors.black),
    ]
    
    row_idx_offset = 2
    
    def find_and_style_milestones(items, current_row_idx):
        for item in items:
            if item.enabled:
                if item.is_milestone:
                    if item.indent_level == 0:
                        bg_color = colors.HexColor("#991f2b")
                    else:
                        bg_color = colors.HexColor("#D3D3D3")
                    
                    table_style_commands.extend([
                        ('BACKGROUND', (0, current_row_idx), (-1, current_row_idx), bg_color),
                    ])
                current_row_idx += 1
                if item.children:
                    current_row_idx = find_and_style_milestones(item.children, current_row_idx)
        return current_row_idx

    find_and_style_milestones(st.session_state.template_items, row_idx_offset)
    
    full_table.setStyle(TableStyle(table_style_commands))
    elements.append(full_table)
    
    # Add Gantt chart if requested
    if st.session_state.include_gantt:
        gantt_chart_buffer = create_gantt_chart_image()
        if gantt_chart_buffer:
            elements.append(NextPageTemplate('LandscapePage'))
            elements.append(PageBreak())
            
            schedule_title = Paragraph("Project Schedule", 
                                     ParagraphStyle('gantt_title', parent=styles['h2'], alignment=1))
            elements.append(schedule_title)
            elements.append(Spacer(1, 0.1*inch))
            
            temp_gantt = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
            temp_gantt.write(gantt_chart_buffer.read())
            temp_gantt.close()
            
            gantt_image = Image(temp_gantt.name, width=9*inch, height=6.5*inch, kind='proportional')
            gantt_image.hAlign = 'CENTER'
            elements.append(gantt_image)
            
            os.unlink(temp_gantt.name)

    doc.build(elements)
    buffer.seek(0)
    return buffer

# Main App
def main():
    st.title("🏗️ Castillo Engineering: Proposal Generator")
    
    # Initialize template if needed
    if not st.session_state.template_items:
        st.session_state.template_items = create_template_structure()
        st.session_state.item_id_map = build_id_map(st.session_state.template_items)
    
    # Sidebar for project settings
    with st.sidebar:
        st.header("📋 Project Settings")
        
        st.session_state.project_name = st.text_input("Project Name", 
                                                       value=st.session_state.project_name)
        st.session_state.company_name = st.text_input("Company Name", 
                                                      value=st.session_state.company_name)
        st.session_state.project_start_date = st.text_input("Project Start Date (MM/DD/YY)", 
                                                            value=st.session_state.project_start_date)
        
        st.subheader("Logo Settings")
        company_logo = st.file_uploader("Company Logo", type=['png', 'jpg', 'jpeg'])
        if company_logo:
            st.session_state.logo_path = company_logo.read()
        
        client_logo = st.file_uploader("Client Logo", type=['png', 'jpg', 'jpeg'])
        if client_logo:
            st.session_state.client_logo_path = client_logo.read()
        
        st.session_state.include_gantt = st.checkbox("Include Gantt Chart", 
                                                     value=st.session_state.include_gantt)
        
        st.divider()
        
        # Template operations
        st.header("📁 Template Operations")
        
        # Save template
        if st.button("💾 Save Template", use_container_width=True):
            template_data = {
                'project_name': st.session_state.project_name,
                'company_name': st.session_state.company_name,
                'project_start_date': st.session_state.project_start_date,
                'items': [item.to_dict() for item in st.session_state.template_items]
            }
            json_str = json.dumps(template_data, indent=2)
            st.download_button(
                label="📥 Download Template JSON",
                data=json_str,
                file_name="proposal_template.json",
                mime="application/json"
            )
        
        # Load template
        uploaded_file = st.file_uploader("Load Template", type=['json'])
        if uploaded_file is not None:
            template_data = json.load(uploaded_file)
            st.session_state.project_name = template_data.get('project_name', '')
            st.session_state.company_name = template_data.get('company_name', '')
            st.session_state.project_start_date = template_data.get('project_start_date', '')
            st.session_state.template_items = [ProposalItem.from_dict(item_data) 
                                              for item_data in template_data.get('items', [])]
            st.session_state.item_id_map = build_id_map(st.session_state.template_items)
            st.success("Template loaded successfully!")
            st.rerun()
    
    # Main content area
    tab1, tab2, tab3 = st.tabs(["📊 Task Management", "🔗 Dependencies", "📄 Generate PDF"])
    
    with tab1:
        col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
        with col1:
            if st.button("➕ Add Custom Item", use_container_width=True):
                st.session_state.show_add_dialog = True
        with col2:
            if st.button("🔄 Reset to Default", use_container_width=True):
                st.session_state.template_items = create_template_structure()
                st.session_state.item_id_map = build_id_map(st.session_state.template_items)
                st.rerun()
        with col3:
            if st.button("🧹 Clear All Prices", use_container_width=True):
                for item in st.session_state.item_id_map.values():
                    item.price = 0
                st.rerun()
        with col4:
            if st.button("📅 Calculate Dates", use_container_width=True):
                if calculate_all_dates():
                    st.success("Dates calculated successfully!")
                    st.rerun()
        
        # Add custom item dialog
        if st.session_state.show_add_dialog:
            with st.form("add_item_form"):
                st.subheader("Add Custom Item")
                new_name = st.text_input("Name")
                new_duration = st.number_input("Duration (days)", min_value=0, value=0)
                new_price = st.number_input("Price ($)", min_value=0, value=0)
                new_is_milestone = st.checkbox("Is Milestone")
                new_is_section = st.checkbox("Add as new section")
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.form_submit_button("Add"):
                        if new_is_section:
                            new_item = ProposalItem(new_name, math.ceil(new_duration), 
                                                   new_price, "", True, 0)
                            st.session_state.template_items.append(new_item)
                        else:
                            new_item = ProposalItem(new_name, math.ceil(new_duration), 
                                                   new_price, "", new_is_milestone, 0)
                            st.session_state.template_items.append(new_item)
                        
                        st.session_state.item_id_map = build_id_map(st.session_state.template_items)
                        st.session_state.show_add_dialog = False
                        st.rerun()
                with col2:
                    if st.form_submit_button("Cancel"):
                        st.session_state.show_add_dialog = False
                        st.rerun()
        
        # Display task tree
        st.subheader("Project Tasks")
        
        # Headers
        col1, col2, col3, col4, col5, col6, col7, col8 = st.columns([3, 1, 1, 1, 1, 1, 0.5, 0.5])
        col1.markdown("**Task/Milestone**")
        col2.markdown("**Duration**")
        col3.markdown("**Price**")
        col4.markdown("**Start**")
        col5.markdown("**End**")
        col6.markdown("**Predecessor**")
        col7.markdown("**Enable**")
        col8.markdown("**Edit**")
        
        st.divider()
        
        # Render the tree
        render_item_tree(st.session_state.template_items)
    
    with tab2:
        st.subheader("Dependency Management")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🔄 Reset Sequential", use_container_width=True):
                all_tasks = []
                def collect_all_tasks(item_list):
                    for item in item_list:
                        if not item.is_milestone:
                            all_tasks.append(item)
                        if item.children:
                            collect_all_tasks(item.children)
                
                collect_all_tasks(st.session_state.template_items)
                for i in range(1, len(all_tasks)):
                    all_tasks[i].predecessor_id = all_tasks[i-1].id
                st.success("Reset to sequential predecessors!")
                st.rerun()
        
        with col2:
            if st.button("🧹 Clear All Links", use_container_width=True):
                for item in st.session_state.item_id_map.values():
                    item.predecessor_id = None
                st.success("Cleared all predecessor links!")
                st.rerun()
        
        # Edit predecessor dialog
        if st.session_state.editing_item:
            item_to_edit = st.session_state.item_id_map.get(st.session_state.editing_item)
            if item_to_edit:
                st.divider()
                st.subheader(f"Edit Predecessor for: {item_to_edit.name}")
                
                possible_preds = {i.name: i.id for i in st.session_state.item_id_map.values() 
                                if not i.is_milestone and i.id != item_to_edit.id}
                
                current_pred_name = ""
                if item_to_edit.predecessor_id:
                    for name, pid in possible_preds.items():
                        if pid == item_to_edit.predecessor_id:
                            current_pred_name = name
                            break
                
                pred_name = st.selectbox("Predecessor Task", 
                                        options=["None"] + list(possible_preds.keys()),
                                        index=0 if not current_pred_name else list(possible_preds.keys()).index(current_pred_name) + 1)
                
                pred_type = st.selectbox("Link Type", 
                                        options=['FS', 'SS', 'FF', 'SF'],
                                        index=['FS', 'SS', 'FF', 'SF'].index(item_to_edit.predecessor_type))
                
                lag = st.number_input("Lag (days)", value=item_to_edit.lag)
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button("💾 Save"):
                        if pred_name != "None" and pred_name in possible_preds:
                            item_to_edit.predecessor_id = possible_preds[pred_name]
                        else:
                            item_to_edit.predecessor_id = None
                        item_to_edit.predecessor_type = pred_type
                        item_to_edit.lag = lag
                        st.session_state.editing_item = None
                        st.rerun()
                with col2:
                    if st.button("🗑️ Clear"):
                        item_to_edit.predecessor_id = None
                        st.session_state.editing_item = None
                        st.rerun()
                with col3:
                    if st.button("❌ Cancel"):
                        st.session_state.editing_item = None
                        st.rerun()
    
    with tab3:
        st.subheader("Generate PDF Proposal")
        
        if st.button("📄 Generate PDF", type="primary", use_container_width=True):
            with st.spinner("Generating PDF..."):
                try:
                    pdf_buffer = create_pdf(
                        company_logo_bytes=st.session_state.logo_path,
                        client_logo_bytes=st.session_state.client_logo_path
                    )
                    
                    st.success("PDF generated successfully!")
                    
                    st.download_button(
                        label="📥 Download PDF",
                        data=pdf_buffer,
                        file_name=f"{st.session_state.project_name.replace(' ', '_')}_proposal.pdf",
                        mime="application/pdf"
                    )
                except Exception as e:
                    st.error(f"Failed to generate PDF: {str(e)}")

if __name__ == "__main__":
    main()