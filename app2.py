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
import sys
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import uuid
import io
import math
from st_aggrid import AgGrid, GridOptionsBuilder, JsCode, GridUpdateMode, DataReturnMode

# --- HELPER FUNCTION FOR FINDING ASSETS ---
def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for Streamlit. """
    base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, "assets", relative_path)

class ProposalItem:
    """Represents a single task or milestone in the project."""
    def __init__(self, name, duration=0, price=0, start_date="", is_milestone=False, indent_level=0, enabled=True, item_id=None, predecessor_id=None, predecessor_type='FS', lag=0):
        self.name = name
        self.duration = duration
        self.price = price
        self.start_date = start_date
        self.end_date = ""
        self.is_milestone = is_milestone
        self.indent_level = indent_level
        self.enabled = enabled
        self.children = []
        self.parent = None
        self.id = item_id if item_id else str(uuid.uuid4())
        self.predecessor_id = predecessor_id
        self.predecessor_type = predecessor_type
        self.lag = lag

    def to_dict(self):
        """Converts the object to a dictionary for serialization."""
        return {
            'id': self.id, 'name': self.name, 'duration': self.duration, 'price': self.price,
            'start_date': self.start_date, 'end_date': self.end_date, 'is_milestone': self.is_milestone,
            'indent_level': self.indent_level, 'enabled': self.enabled, 'predecessor_id': self.predecessor_id,
            'predecessor_type': self.predecessor_type, 'lag': self.lag,
            'children': [child.to_dict() for child in self.children]
        }

    @classmethod
    def from_dict(cls, data, parent=None):
        """Creates an object from a dictionary."""
        item = cls(
            name=data['name'], duration=math.ceil(float(data.get('duration', 0))), price=data['price'],
            start_date=data['start_date'], is_milestone=data['is_milestone'],
            indent_level=data['indent_level'], enabled=data.get('enabled', True),
            item_id=data.get('id', str(uuid.uuid4())), predecessor_id=data.get('predecessor_id'),
            predecessor_type=data.get('predecessor_type', 'FS'), lag=data.get('lag', 0)
        )
        item.parent = parent
        item.end_date = data.get('end_date', '')
        item.children = [cls.from_dict(child_data, parent=item) for child_data in data.get('children', [])]
        return item

def create_template_structure():
    """Creates the full default template structure with sequential predecessors."""
    items = []
    
    # This function is collapsed for brevity, but it's the same as the previous version.
    # Project Initiation
    proj_init = ProposalItem("Project Initiation", is_milestone=True, indent_level=0)
    proj_init.children = [
        ProposalItem("Deposit & Contract Signed", indent_level=1),
        ProposalItem("Notice to Proceed", indent_level=1),
        ProposalItem("Civil Start - Civil Due Diligence", duration=1, indent_level=1),
        ProposalItem("Electrical Start - Electrical Due Diligence", duration=1, indent_level=1),
    ]
    items.append(proj_init)

    # Civil Engineering
    civil_eng = ProposalItem("Civil Engineering", is_milestone=True, indent_level=0)
    design_30_civil = ProposalItem("30% Design", is_milestone=True, indent_level=1)
    design_30_civil.children = [
        ProposalItem("30% - Planset/ Basis of Design", 20, 20000, indent_level=2),
        ProposalItem("Pre-Development Hydrology Study", 10, 10000, indent_level=2),
        ProposalItem("Client Review", 10, 0, indent_level=2),
    ]
    design_60_civil = ProposalItem("60% Design", is_milestone=True, indent_level=1)
    design_60_civil.children = [
        ProposalItem("60% - Planset", 25, 110000, indent_level=2),
        ProposalItem("Stormwater Pollution Prevention Plan", 10, 6000, indent_level=2),
        ProposalItem("Post-Development Hydrology Study", 10, 15000, indent_level=2),
        ProposalItem("Stormwater Management Report", 15, 12000, indent_level=2),
        ProposalItem("Client Review", 10, 0, indent_level=2),
    ]
    design_90_civil = ProposalItem("90% Design", is_milestone=True, indent_level=1)
    design_90_civil.children = [
        ProposalItem("90% - Planset", 5, 35000, indent_level=2),
        ProposalItem("Client Review", 10, 0, indent_level=2),
    ]
    ifc_design_civil = ProposalItem("IFC Design", is_milestone=True, indent_level=1)
    ifc_design_civil.children = [ProposalItem("IFC - Planset", 15, 56500, indent_level=2)]
    studies_update = ProposalItem("Studies Updates", 5, 6500, is_milestone=True, indent_level=1)
    studies_update.children = [
        ProposalItem("Stormwater Pollution Prevention Plan", 5, 1000, indent_level=2),
        ProposalItem("Post-Development Hydrology Study", 5, 2500, indent_level=2),
        ProposalItem("Stormwater Management Report", 5, 3000, indent_level=2),
    ]
    civil_eng.children = [design_30_civil, design_60_civil, design_90_civil, ifc_design_civil, studies_update]
    items.append(civil_eng)

    # Electrical Engineering
    elec_eng = ProposalItem("Electrical Engineering", is_milestone=True, indent_level=0)
    design_30_elec = ProposalItem("30% Design", is_milestone=True, indent_level=1)
    design_30_elec.children = [
        ProposalItem("30% - Planset/Basis of Design", 11, 40000, indent_level=2),
        ProposalItem("Reactive Power Study", 6, 18500, indent_level=2),
        ProposalItem("MV - Short Circuit Study", 5, 6500, indent_level=2),
        ProposalItem("SAM Model", 3, 5000, indent_level=2),
        ProposalItem("PV SYST", 3, 5000, indent_level=2),
        ProposalItem("Client Review", 10, 0, indent_level=2),
    ]
    design_60_elec = ProposalItem("60% Design", is_milestone=True, indent_level=1)
    design_60_elec.children = [
        ProposalItem("60% - Planset", 14, 80000, indent_level=2),
        ProposalItem("DC - Short Circuit Study", 3, 6500, indent_level=2),
        ProposalItem("Under Ground Cable Thermal Study", 8, 10000, indent_level=2),
        ProposalItem("Grounding Study", 8, 13000, indent_level=2),
        ProposalItem("Client Review", 10, 0, indent_level=2),
    ]
    design_90_elec = ProposalItem("90% Design", is_milestone=True, indent_level=1)
    design_90_elec.children = [
        ProposalItem("90% - Planset", 13, 63500, indent_level=2),
        ProposalItem("Load Flow Study", 2, 13000, indent_level=2),
        ProposalItem("Coordination Study", 2, 9500, indent_level=2),
        ProposalItem("Arc Flash Study", 5, 13000, indent_level=2),
        ProposalItem("Client Review", 10, 0, indent_level=2),
    ]
    ifc_design_elec = ProposalItem("IFC Design", is_milestone=True, indent_level=1)
    ifc_design_elec.children = [ProposalItem("IFC - Planset", 10, 13000, indent_level=2)]
    elec_eng.children = [design_30_elec, design_60_elec, design_90_elec, ifc_design_elec]
    items.append(elec_eng)

    # Structural Engineering
    struct_eng = ProposalItem("Structural Engineering", is_milestone=True, indent_level=0)
    struct_eng.children = [ProposalItem("Structural Engineering (Except racking foundation design)", 10, 25000, indent_level=1)]
    items.append(struct_eng)

    # Project Closeout
    items.append(ProposalItem("Project Closeout", is_milestone=True, indent_level=0))


    all_tasks = []
    def setup_hierarchy(item_list, parent=None):
        for item in item_list:
            item.parent = parent
            if not item.is_milestone: all_tasks.append(item)
            if item.children: setup_hierarchy(item.children, item)
    
    setup_hierarchy(items)
    for i in range(1, len(all_tasks)):
        all_tasks[i].predecessor_id = all_tasks[i-1].id
        
    return items

def get_all_items_recursive(items):
    """Recursively get all items and their children into a flat list."""
    all_items = []
    for item in items:
        all_items.append(item)
        if item.children:
            all_items.extend(get_all_items_recursive(item.children))
    return all_items

def build_id_map(items):
    """Builds the item_id_map from the hierarchical structure."""
    id_map = {}
    def recurse(item_list):
        for item in item_list:
            id_map[item.id] = item
            if item.children:
                recurse(item.children)
    recurse(items)
    return id_map

def flatten_for_aggrid(items):
    """Flattens the data for AgGrid's tree data format."""
    flat_list = []
    item_id_map = st.session_state.item_id_map
    def recurse(item_list, path):
        for i, item in enumerate(item_list):
            current_path = path + [item.name]
            pred_name = "None"
            if item.predecessor_id and item.predecessor_id in item_id_map:
                pred_name = item_id_map[item.predecessor_id].name
            
            row = {
                'id': item.id,
                'dataPath': current_path,
                'name': item.name,
                'enabled': item.enabled, 'duration': item.duration, 'price': item.price,
                'start_date': item.start_date, 'end_date': item.end_date,
                'predecessor': pred_name, 'type': item.predecessor_type, 'lag': item.lag,
                'is_milestone': item.is_milestone
            }
            flat_list.append(row)
            if item.children:
                recurse(item.children, current_path)
    recurse(items, [])
    return flat_list

def unflatten_from_aggrid(grid_df):
    """Rebuilds the hierarchical structure from AgGrid data."""
    if grid_df is None or grid_df.empty:
        return []
    
    grid_data = grid_df.to_dict('records')
    
    # Create all items first
    items_by_id = {
        row['id']: ProposalItem(
            item_id=row['id'],
            name=row['name'],
            duration=int(row['duration']),
            price=int(row['price']),
            start_date=row['start_date'],
            lag=int(row['lag']),
            predecessor_type=row['type'],
            enabled=row['enabled'],
            is_milestone=row['is_milestone']
        ) for row in grid_data
    }
    
    # Link predecessors
    for row in grid_data:
        item = items_by_id[row['id']]
        pred_name = row['predecessor']
        item.predecessor_id = None # Reset first
        # Find predecessor by name (less robust than ID, but necessary here)
        for p_item in items_by_id.values():
            if p_item.name == pred_name:
                item.predecessor_id = p_item.id
                break

    # Rebuild the hierarchy
    new_tree = []
    parent_map = {0: new_tree}

    for row in grid_data:
        item = items_by_id[row['id']]
        path = row['dataPath']
        indent = len(path) - 1
        item.indent_level = indent
        
        parent_list = parent_map.get(indent, new_tree)
        parent_list.append(item)
        
        if item.is_milestone:
            parent_map[indent + 1] = item.children
            
    # Set parent attributes
    def set_parents(item_list, parent=None):
        for item in item_list:
            item.parent = parent
            set_parents(item.children, item)
    set_parents(new_tree)

    return new_tree

def get_parent_options():
    """Generates a dictionary of formatted milestone names for the parent dropdown."""
    options = {"(Add as top-level section)": None}
    def recurse(items):
        for item in items:
            if item.is_milestone:
                prefix = "· " * item.indent_level
                options[f"{prefix}{item.name}"] = item.id
                if item.children:
                    recurse(item.children)
    recurse(st.session_state.template_items)
    return options

# --- Core Logic Functions (Date Calculation, PDF Generation) ---
def _add_business_days(start_date_str, days_to_add):
    if not start_date_str: return ""
    try: current_date = datetime.strptime(start_date_str, "%m/%d/%y")
    except ValueError: return ""
    step = timedelta(days=1) if days_to_add >= 0 else timedelta(days=-1)
    days_counted = 0
    days_to_add = int(days_to_add)
    if days_to_add > 0: days_to_add -= 1
    while current_date.weekday() >= 5: current_date += timedelta(days=1)
    while days_counted < abs(days_to_add):
        current_date += step
        if current_date.weekday() < 5: days_counted += 1
    while current_date.weekday() >= 5: current_date += step
    return current_date.strftime("%m/%d/%y")

def calculate_all_dates():
    """Performs a full recalculation of all dates from scratch."""
    # Reset dates only for tasks that have predecessors, preserving manual start dates
    for item in st.session_state.item_id_map.values():
        if item.predecessor_id:
            item.start_date = ""
        item.end_date = ""

    all_tasks = [item for item in st.session_state.item_id_map.values() if item.enabled and not item.is_milestone]
    item_id_map = st.session_state.item_id_map
    graph = {item.id: [] for item in all_tasks}
    in_degree = {item.id: 0 for item in all_tasks}
    for item in all_tasks:
        if item.predecessor_id and item.predecessor_id in item_id_map:
            pred = item_id_map[item.predecessor_id]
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
            if in_degree[v_id] == 0: queue.append(v_id)
    if len(sorted_order) != len(all_tasks):
        st.error("A circular dependency was detected. Please fix the predecessors.")
        return
    project_start = st.session_state.project_start_date
    for item_id in sorted_order:
        item = item_id_map[item_id]
        pred_item = item_id_map.get(item.predecessor_id) if item.predecessor_id else None
        if pred_item and pred_item.enabled and pred_item.end_date:
            if item.predecessor_type == 'FS': item.start_date = _add_business_days(pred_item.end_date, item.lag + 1)
            elif item.predecessor_type == 'SS': item.start_date = _add_business_days(pred_item.start_date, item.lag)
            elif item.predecessor_type == 'FF':
                finish_date = _add_business_days(pred_item.end_date, item.lag)
                item.start_date = _add_business_days(finish_date, -item.duration + 1)
            elif item.predecessor_type == 'SF':
                finish_date = _add_business_days(pred_item.start_date, item.lag)
                item.start_date = _add_business_days(finish_date, -item.duration + 1)
        else:
            # If no predecessor, use existing start date, or fall back to project start.
            item.start_date = item.start_date or project_start
        item.end_date = _add_business_days(item.start_date, item.duration)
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
        start_date, end_date = mdates.date2num(task["start"]), mdates.date2num(task["end"])
        duration = end_date - start_date
        ax.barh(i, duration, left=start_date, height=0.6, align='center', color='#991f2b', edgecolor='black')
    ax.set_yticks(range(len(y_labels))); ax.set_yticklabels(y_labels, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel('Date', fontsize=11); ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y')); ax.xaxis.set_minor_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.grid(True, which='major', axis='x', linestyle='-', color='gray', linewidth=0.7)
    ax.grid(True, which='minor', axis='x', linestyle='--', color='lightgray', linewidth=0.5)
    if tasks:
        min_date, max_date = min(t['start'] for t in tasks), max(t['end'] for t in tasks)
        ax.set_xlim(min_date - timedelta(days=15), max_date + timedelta(days=15))
    fig.autofmt_xdate(rotation=45, ha='right'); fig.subplots_adjust(left=0.3, right=0.95, top=0.95, bottom=0.15)
    buf = io.BytesIO(); plt.savefig(buf, format='png', dpi=300); plt.close(fig); buf.seek(0)
    return buf

def create_pdf_logic(filename_or_buffer, project_name, company_name, logo_bytes, client_logo_bytes, include_gantt):
    try:
        font_name, font_name_bold = 'Jost', 'Jost-Bold'
        try:
            pdfmetrics.registerFont(TTFont(font_name, resource_path('Jost-Regular.ttf')))
            pdfmetrics.registerFont(TTFont(font_name_bold, resource_path('Jost-Bold.ttf')))
        except Exception:
            font_name, font_name_bold = 'Helvetica', 'Helvetica-Bold'
        
        doc = BaseDocTemplate(filename_or_buffer, topMargin=0.5*inch, bottomMargin=0.4*inch, leftMargin=0.3*inch, rightMargin=0.3*inch)
        portrait_frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='portrait_frame')
        l_width, l_height = landscape(letter)
        landscape_frame = Frame(doc.leftMargin, doc.bottomMargin, l_width - doc.leftMargin - doc.rightMargin, l_height - doc.bottomMargin - doc.topMargin, id='landscape_frame')
        doc.addPageTemplates([PageTemplate(id='PortraitPage', frames=[portrait_frame]), PageTemplate(id='LandscapePage', frames=[landscape_frame], pagesize=landscape(letter))])
        
        elements = []
        styles = getSampleStyleSheet()
        
        def count_enabled_items(items):
            count = 0
            for item in items:
                if item.enabled:
                    count += 1
                    if item.children: count += count_enabled_items(item.children)
            return count
        num_rows = count_enabled_items(st.session_state.template_items) + 2

        if num_rows <= 35: font_size, leading, header_font_size, header_leading, col_widths, h_pad, r_pad = 9, 11, 10, 13, [3.5*inch, 0.8*inch, 1.0*inch, 1.0*inch, 1.6*inch], 5, 3
        elif num_rows <= 45: font_size, leading, header_font_size, header_leading, col_widths, h_pad, r_pad = 8, 10, 9, 12, [3.4*inch, 0.7*inch, 1.0*inch, 1.0*inch, 1.3*inch], 4, 2
        else: font_size, leading, header_font_size, header_leading, col_widths, h_pad, r_pad = 6.5, 8, 8, 11, [3.3*inch, 0.7*inch, 1.0*inch, 1.0*inch, 1.2*inch], 3, 1

        header_project_style = ParagraphStyle('header_project_style', fontName=font_name_bold, fontSize=14)
        table_text_style = ParagraphStyle('table_text_style', fontName=font_name, fontSize=font_size, leading=leading)
        table_bold_style = ParagraphStyle('table_bold_style', fontName=font_name_bold, fontSize=font_size, leading=leading)
        table_bold_white_style = ParagraphStyle('table_bold_white_style', fontName=font_name_bold, fontSize=font_size, leading=leading, textColor=colors.white)
        table_header_style_left = ParagraphStyle('table_header_style_left', fontName=font_name_bold, fontSize=header_font_size, leading=header_leading, textColor=colors.white)
        table_header_style_right = ParagraphStyle('table_header_style_right', parent=table_header_style_left, alignment=2)
        
        logo = Image(io.BytesIO(logo_bytes), width=2.0*inch, height=1.0*inch, kind='proportional') if logo_bytes else Spacer(0,0)
        logo.hAlign = 'RIGHT'
        client_logo = Image(io.BytesIO(client_logo_bytes), width=2.0*inch, height=1.0*inch, kind='proportional') if client_logo_bytes else Spacer(0,0)
        client_logo.hAlign = 'CENTER'
        header_left_para = Paragraph(f"<font color='#991f2b'>{company_name}<br/>{project_name}</font>", header_project_style)
        header_table = Table([[header_left_para, client_logo, logo]], colWidths=[3.0*inch, 2.9*inch, 2.0*inch], style=[('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('TOPPADDING', (0,0), (-1,-1), 15)])
        elements.extend([header_table, Spacer(1, 0.2*inch)])

        all_table_data = []
        table_header_row = [Paragraph('Project Milestones', table_header_style_left), Paragraph('Days', table_header_style_left), Paragraph('Start', table_header_style_left), Paragraph('Finish', table_header_style_left), Paragraph('Price', table_header_style_right)]
        all_table_data.append(table_header_row)

        total_price = sum(item.price for item in st.session_state.template_items if item.enabled and item.indent_level == 0)
        valid_dates = [datetime.strptime(dt, "%m/%d/%y") for item in get_all_items_recursive(st.session_state.template_items) if item.enabled for dt in (item.start_date, item.end_date) if dt]
        earliest_start, latest_end, total_duration = "", "", 0
        if valid_dates:
            start_dt, end_dt = min(valid_dates), max(valid_dates)
            earliest_start, latest_end = start_dt.strftime("%m/%d/%y"), end_dt.strftime("%m/%d/%y")
            total_duration = sum(1 for d in range((end_dt - start_dt).days + 1) if (start_dt + timedelta(days=d)).weekday() < 5)

        summary_row = [Paragraph(f"<b>{project_name}</b>", table_bold_white_style), Paragraph(str(total_duration), table_bold_white_style), Paragraph(earliest_start, table_bold_white_style), Paragraph(latest_end, table_bold_white_style), Paragraph(f"${total_price:,}", ParagraphStyle('p', parent=table_bold_white_style, alignment=2))]
        all_table_data.append(summary_row)

        def build_table_rows_recursive(items):
            for item in items:
                if item.enabled:
                    is_main_milestone = item.is_milestone and item.indent_level == 0
                    current_style = table_bold_white_style if is_main_milestone else (table_bold_style if item.is_milestone else table_text_style)
                    name_text = f"{'&nbsp;' * 4 * item.indent_level}{item.name}"
                    if item.is_milestone: name_text = f"<b>{name_text}</b>"
                    row_data = [Paragraph(name_text, current_style), Paragraph(str(item.duration), current_style), Paragraph(item.start_date, current_style), Paragraph(item.end_date, current_style), Paragraph(f"${item.price:,}" if item.price > 0 else ("$0" if item.is_milestone else ""), ParagraphStyle('p', parent=current_style, alignment=2))]
                    all_table_data.append(row_data)
                    if item.children: build_table_rows_recursive(item.children)
        build_table_rows_recursive(st.session_state.template_items)

        full_table = Table(all_table_data, colWidths=col_widths, repeatRows=1)
        table_style_cmds = [('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('TOPPADDING', (0,0), (-1,0), h_pad), ('BOTTOMPADDING', (0,0), (-1,0), h_pad), ('TOPPADDING', (0,1), (-1,-1), r_pad), ('BOTTOMPADDING', (0,1), (-1,-1), r_pad), ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#991f2b")), ('LINEBELOW', (0,0), (-1,0), 0.5, colors.black), ('BACKGROUND', (0,1), (-1,1), colors.black), ('LINEBELOW', (0,1), (-1,1), 0.5, colors.black), ('BOX', (0,0), (-1,-1), 1, colors.black)]
        row_idx_offset = 2
        def find_and_style_milestones(items, current_row_idx):
            for item in items:
                if item.enabled:
                    if item.is_milestone:
                        bg_color = colors.HexColor("#991f2b") if item.indent_level == 0 else colors.HexColor("#D3D3D3")
                        table_style_cmds.append(('BACKGROUND', (0, current_row_idx), (-1, current_row_idx), bg_color))
                    current_row_idx += 1
                    if item.children: current_row_idx = find_and_style_milestones(item.children, current_row_idx)
            return current_row_idx
        find_and_style_milestones(st.session_state.template_items, row_idx_offset)
        full_table.setStyle(TableStyle(table_style_cmds))
        elements.append(full_table)
        
        if include_gantt:
            gantt_chart_buffer = create_gantt_chart_image()
            if gantt_chart_buffer:
                elements.extend([NextPageTemplate('LandscapePage'), PageBreak(), Paragraph("Project Schedule", styles['h2']), Spacer(1, 0.1*inch), Image(gantt_chart_buffer, width=9*inch, height=6.5*inch, hAlign='CENTER')])

        doc.build(elements)
        return True, None
    except Exception as e:
        return False, str(e)


# --- Streamlit App UI ---
st.set_page_config(layout="wide", page_title="Castillo Engineering: Proposal Generator")
st.title("Castillo Engineering: Proposal Generator")

# --- Initialize Session State ---
if 'template_items' not in st.session_state:
    st.session_state.template_items = create_template_structure()
if 'item_id_map' not in st.session_state:
    st.session_state.item_id_map = build_id_map(st.session_state.template_items)
if 'project_name' not in st.session_state: st.session_state.project_name = "Sample Project"
if 'company_name' not in st.session_state: st.session_state.company_name = "Sample Company LLC"
if 'project_start_date' not in st.session_state: st.session_state.project_start_date = datetime.now().strftime("%m/%d/%y")
if 'linking_item_id' not in st.session_state: st.session_state.linking_item_id = None
if 'action_button_clicked' not in st.session_state:
    st.session_state.action_button_clicked = False
if 'selected_parent_id' not in st.session_state:
    st.session_state.selected_parent_id = None


# --- Header & Controls ---
with st.container(border=True):
    col1, col2, col3 = st.columns([1, 4, 4])
    with col2:
        st.session_state.project_name = st.text_input("Project Name", st.session_state.project_name)
        st.session_state.company_name = st.text_input("Company Name", st.session_state.company_name)
        st.session_state.project_start_date = st.text_input("Project Start Date", st.session_state.project_start_date)
    with col3:
        st.session_state.logo_bytes = st.file_uploader("Upload Company Logo", type=['png', 'jpg', 'jpeg'], key='logo').getvalue() if 'logo' in st.session_state and st.session_state.logo else None
        st.session_state.client_logo_bytes = st.file_uploader("Upload Client Logo", type=['png', 'jpg', 'jpeg'], key='clogo').getvalue() if 'clogo' in st.session_state and st.session_state.clogo else None

# --- Main Action Buttons ---
st.write("### Project Controls")
b1, b2, b3, b4 = st.columns(4)
if b1.button("Calculate Dates", use_container_width=True, type="primary"):
    calculate_all_dates()
    st.session_state.action_button_clicked = True
    st.success("Dates calculated successfully.")
    st.rerun()
if b2.button("Reset Predecessors", use_container_width=True):
    all_tasks = [item for item in st.session_state.item_id_map.values() if not item.is_milestone]
    for i in range(1, len(all_tasks)): all_tasks[i].predecessor_id = all_tasks[i-1].id
    st.session_state.action_button_clicked = True
    st.success("Predecessors reset to default sequential order.")
    st.rerun()
if b3.button("Clear All Predecessors", use_container_width=True):
    for item in st.session_state.item_id_map.values(): item.predecessor_id = None
    st.session_state.action_button_clicked = True
    st.success("All predecessors cleared.")
    st.rerun()
if b4.button("Clear All Prices", use_container_width=True):
    for item in st.session_state.item_id_map.values(): item.price = 0
    st.session_state.action_button_clicked = True
    st.success("All prices cleared.")
    st.rerun()

# --- Interactive AG-Grid Table ---
st.write("### Project Tasks and Milestones")

# JsCode for the link button
link_button_renderer = JsCode("""
    class LinkButtonRenderer {
        init(params) {
            this.params = params;
            this.eGui = document.createElement('div');
            if (params.data.is_milestone) {
                this.eGui.innerHTML = '';
            } else {
                this.eGui.innerHTML = `<button class="btn-link">Link</button>`;
                this.eGui.addEventListener('click', () => this.buttonClicked());
            }
        }
        getGui() {
            return this.eGui;
        }
        buttonClicked() {
            // This sends the row's data back to Streamlit
            this.params.api.sendDataToStreamlit({ 'id': this.params.data.id, 'action': 'link_predecessor' });
        }
    }
""")

# JsCode for cell styling
cell_style_jscode = JsCode("""
function(params) {
    if (params.data.is_milestone) {
        if (params.data.dataPath.length === 1) {
            return {
                'font-weight': 'bold',
                'background-color': '#991f2b',
                'color': 'white'
            };
        } else {
            return {
                'font-weight': 'bold',
                'background-color': '#D3D3D3',
                'color': 'black'
            };
        }
    }
    return null;
}
""")

# Prepare the dataframe for the grid
df_for_grid = pd.DataFrame(flatten_for_aggrid(st.session_state.template_items))

gb = GridOptionsBuilder.from_dataframe(df_for_grid)
gb.configure_default_column(editable=True)
gb.configure_column("name", headerName="Task Name", width=350, cellStyle=cell_style_jscode)
gb.configure_column("enabled", cellRenderer='agCheckboxCellRenderer', width=90)
gb.configure_column("duration", headerName="Duration (days)", type=["numericColumn", "numberColumnFilter", "customNumericFormat"], precision=0, width=120)
gb.configure_column("price", headerName="Price ($)", type=["numericColumn", "numberColumnFilter", "customNumericFormat"], valueFormatter="data.price.toLocaleString()", width=120)
gb.configure_column("predecessor", editable=False)
gb.configure_column("end_date", editable=False)
gb.configure_column("id", hide=True)
gb.configure_column("is_milestone", hide=True)
gb.configure_column("dataPath", hide=True)

# Add the custom Link button column
gb.configure_column("link", headerName="Set Pred.", cellRenderer=link_button_renderer, editable=False, width=100)
gb.configure_selection(selection_mode="single", use_checkbox=False)


gb.configure_grid_options(
    rowDragManaged=True,
    animateRows=True,
    treeData=True,
    getDataPath=JsCode("function(data) { return data.dataPath; }"),
    groupDefaultExpanded=-1, # Expand all groups
)

grid_options = gb.build()

if st.session_state.linking_item_id:
    linking_item_name = st.session_state.item_id_map[st.session_state.linking_item_id].name
    st.info(f"Linking Mode: Click 'Link' on the task that should come **BEFORE** '{linking_item_name}'.")
    if st.button("Cancel Linking"):
        st.session_state.linking_item_id = None
        st.rerun()

grid_response = AgGrid(
    df_for_grid,
    gridOptions=grid_options,
    data_return_mode=DataReturnMode.AS_INPUT,
    update_mode=GridUpdateMode.MODEL_CHANGED,
    allow_unsafe_jscode=True,
    enable_enterprise_modules=False,
    height=600,
    width='100%',
    reload_data=st.session_state.action_button_clicked, # Reload data only when a button is clicked
    key='proposal_grid'
)

# Reset the action button flag after the grid has been rendered
st.session_state.action_button_clicked = False

# Process data returned from the link button
if grid_response.get('data_from_renderer'):
    renderer_data = grid_response['data_from_renderer']
    
    if renderer_data.get('action') == 'link_predecessor':
        clicked_item_id = renderer_data['id']
        
        if clicked_item_id in st.session_state.item_id_map:
            clicked_item_name = st.session_state.item_id_map[clicked_item_id].name

            if st.session_state.linking_item_id:
                # We are in linking mode, set the predecessor
                target_item = st.session_state.item_id_map[st.session_state.linking_item_id]
                if target_item.id != clicked_item_id:
                    target_item.predecessor_id = clicked_item_id
                    st.success(f"Set '{clicked_item_name}' as predecessor for '{target_item.name}'.")
                st.session_state.linking_item_id = None
                st.rerun()
            else:
                # Not in linking mode, so enter it
                st.session_state.linking_item_id = clicked_item_id
                st.rerun()

# Update state if the grid data has changed (drag/drop or cell edit)
returned_df = grid_response['data']
selected_rows = grid_response['selected_rows']

if selected_rows:
    selected_id = selected_rows[0]['id']
    if st.session_state.item_id_map[selected_id].is_milestone:
        st.session_state.selected_parent_id = selected_id

if not df_for_grid.equals(returned_df):
    st.session_state.template_items = unflatten_from_aggrid(returned_df)
    st.session_state.item_id_map = build_id_map(st.session_state.template_items)
    st.rerun()

# --- Item Manipulation ---
with st.expander("Add or Delete Items"):
    ac1, ac2 = st.columns(2)
    with ac1:
        with st.form("new_item_form", clear_on_submit=True):
            st.write("**Add a New Custom Item**")
            new_name = st.text_input("New Item Name")
            new_duration = st.number_input("Duration (days)", min_value=0, step=1)
            new_price = st.number_input("Price ($)", min_value=0, step=100)
            is_milestone = st.checkbox("Is a Milestone/Section Header?")
            
            parent_options = get_parent_options()
            parent_keys = list(parent_options.keys())
            
            # Set default index based on selected row
            default_index = 0
            if st.session_state.selected_parent_id:
                try:
                    # Find the key corresponding to the selected ID
                    selected_key = [key for key, value in parent_options.items() if value == st.session_state.selected_parent_id][0]
                    default_index = parent_keys.index(selected_key)
                except (ValueError, IndexError):
                    default_index = 0 # Fallback
            
            parent_key = st.selectbox("Add under which section?", options=parent_keys, index=default_index)

            submitted = st.form_submit_button("Add Item")
            if submitted and new_name:
                parent_id = parent_options[parent_key]
                parent_item = st.session_state.item_id_map.get(parent_id)
                indent = parent_item.indent_level + 1 if parent_item else 0
                new_item = ProposalItem(new_name, new_duration, new_price, is_milestone=is_milestone, indent_level=indent)
                
                if parent_item:
                    new_item.parent = parent_item
                    parent_item.children.append(new_item)
                else:
                    st.session_state.template_items.append(new_item)
                
                st.session_state.item_id_map = build_id_map(st.session_state.template_items)
                st.session_state.action_button_clicked = True
                st.success(f"Added '{new_name}'.")
                st.rerun()
    with ac2:
        st.write("**Delete an Item**")
        item_names_to_delete = {item.name: item.id for item in st.session_state.item_id_map.values()}
        if item_names_to_delete: # Check if there are items to delete
            item_to_delete_name = st.selectbox("Select Item to Delete", options=item_names_to_delete.keys())
            if st.button(f"Delete '{item_to_delete_name}'", type="secondary"):
                if item_to_delete_name in item_names_to_delete:
                    item_id_to_delete = item_names_to_delete[item_to_delete_name]
                    def delete_item_recursive(items_list, id_to_del):
                        items_list[:] = [i for i in items_list if i.id != id_to_del]
                        for i in items_list:
                            if i.children:
                                delete_item_recursive(i.children, id_to_del)
                    
                    delete_item_recursive(st.session_state.template_items, item_id_to_delete)
                    st.session_state.item_id_map = build_id_map(st.session_state.template_items)
                    st.session_state.action_button_clicked = True
                    st.success(f"Deleted {item_to_delete_name}.")
                    st.rerun()

# --- Save, Load, and Generate PDF ---
st.write("---")
st.write("### Finalize and Export")
fc1, fc2, fc3 = st.columns([1,1,2])

template_json = json.dumps([item.to_dict() for item in st.session_state.template_items], indent=2)
fc1.download_button(label="Save Template", data=template_json, file_name="proposal_template.json", mime="application/json", use_container_width=True)

loaded_template_file = fc2.file_uploader("Load Template", type=['json'], key="template_loader", label_visibility="collapsed")
if loaded_template_file:
    try:
        template_data = json.load(loaded_template_file)
        st.session_state.template_items = [ProposalItem.from_dict(d) for d in template_data]
        st.session_state.item_id_map = build_id_map(st.session_state.template_items)
        st.success("Template loaded successfully!")
        st.rerun()
    except Exception as e: st.error(f"Failed to load template: {e}")

include_gantt = fc3.checkbox("Include Gantt Chart in PDF", value=True)
if st.button("Generate PDF Proposal", type="primary", use_container_width=True):
    with st.spinner("Generating PDF..."):
        pdf_buffer = io.BytesIO()
        success, error_msg = create_pdf_logic(pdf_buffer, st.session_state.project_name, st.session_state.company_name, st.session_state.logo_bytes, st.session_state.client_logo_bytes, include_gantt)
        if success:
            st.success("PDF Generated Successfully!")
            st.download_button(label="Download PDF", data=pdf_buffer.getvalue(), file_name=f"{st.session_state.project_name}_Proposal.pdf", mime="application/pdf")
        else:
            st.error(f"Failed to generate PDF: {error_msg}")
