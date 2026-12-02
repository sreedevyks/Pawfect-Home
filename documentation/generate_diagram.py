"""
Pawfect Home – Master Chen ER Diagram Generator
Produces:
1. documentation/Pawfect_Home_ER_Diagram.svg
2. documentation/Pawfect_Home_ER_Diagram.drawio
3. documentation/Pawfect_Home_ER_Diagram.png
"""

import os
import math
import subprocess
import xml.etree.ElementTree as ET

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = BASE_DIR
os.makedirs(OUT_DIR, exist_ok=True)

SVG_PATH = os.path.join(OUT_DIR, 'Pawfect_Home_ER_Diagram.svg')
PNG_PATH = os.path.join(OUT_DIR, 'Pawfect_Home_ER_Diagram.png')
DRAWIO_PATH = os.path.join(OUT_DIR, 'Pawfect_Home_ER_Diagram.drawio')

WIDTH = 4200
HEIGHT = 3000

# Color Palette (Restrained Academic Theme)
PALETTE = {
    'bg': '#FFFFFF',
    'entity_fill': '#EBF3FA',
    'entity_stroke': '#1B4F72',
    'entity_text': '#0B2545',
    'rel_fill': '#F5EEF8',
    'rel_stroke': '#6C3483',
    'rel_text': '#4A235A',
    'attr_fill': '#FDFEFE',
    'attr_stroke': '#5D6D7E',
    'attr_text': '#1C2833',
    'pk_fill': '#FEF9E7',
    'pk_stroke': '#B7950B',
    'pk_text': '#7D6608',
    'line': '#2C3E50',
    'badge_fill': '#FFFFFF',
    'badge_stroke': '#BDC3C7',
    'card_text': '#A93226',
    'note_fill': '#FDEDEC',
    'note_stroke': '#E74C3C',
    'note_text': '#78281F',
    'group_box': 'rgba(235, 245, 251, 0.45)',
    'group_stroke': '#AED6F1'
}

# 19 Entities Specification
ENTITIES = {
    'User': {
        'x': 2000, 'y': 1500, 'w': 170, 'h': 65,
        'pk': 'id',
        'attrs': ['username', 'email', 'first_name', 'last_name', 'date_joined', 'is_active'],
        'attr_coords': [
            (1810, 1420), (1810, 1480), (1810, 1540), (1810, 1600),
            (2190, 1420), (2190, 1480), (2190, 1540) # 1 pk + 6 attrs = 7 ovals
        ]
    },
    'UserProfile': {
        'x': 1480, 'y': 1500, 'w': 180, 'h': 65,
        'pk': 'profile_id',
        'attrs': ['role', 'phone', 'address', 'profile_photo'],
        'attr_coords': [
            (1310, 1430), (1310, 1490), (1310, 1550), (1310, 1610), (1480, 1610)
        ]
    },
    'Notification': {
        'x': 2000, 'y': 1850, 'w': 180, 'h': 65,
        'pk': 'notification_id',
        'attrs': ['title', 'message', 'notification_type', 'related_reference', 'target_url', 'is_read', 'created_at'],
        'attr_coords': [
            (1780, 1800), (1780, 1860), (1780, 1920), (1780, 1980),
            (2220, 1800), (2220, 1860), (2220, 1920), (2220, 1980)
        ]
    },
    'Shelter': {
        'x': 2000, 'y': 400, 'w': 160, 'h': 65,
        'pk': 'shelter_id',
        'attrs': ['name', 'address', 'contact', 'capacity'],
        'attr_coords': [
            (1810, 340), (1810, 400), (1810, 460),
            (2190, 340), (2190, 460)
        ]
    },
    'ShelterExpense': {
        'x': 2650, 'y': 400, 'w': 180, 'h': 65,
        'pk': 'expense_id',
        'attrs': ['title', 'category', 'description', 'amount', 'expense_date', 'receipt_document', 'created_at'],
        'attr_coords': [
            (2650, 290), # PK expense_id (top center)
            (2480, 320), (2820, 320),
            (2480, 480), (2650, 510), (2820, 480),
            (2920, 440), (2920, 360)
        ]
    },
    'Pet': {
        'x': 1500, 'y': 750, 'w': 170, 'h': 65,
        'pk': 'pet_id',
        'attrs': ['name', 'species', 'breed', 'age', 'gender', 'description', 'intake_source', 'intake_date', 'adoption_fee', 'status'],
        'attr_coords': [
            (1300, 680), (1300, 740), (1300, 800), (1300, 860),
            (1500, 900), (1630, 900),
            (1700, 670), (1700, 730), (1700, 790), (1700, 850), (1500, 610)
        ]
    },
    'SurrenderRequest': {
        'x': 950, 'y': 1050, 'w': 195, 'h': 65,
        'pk': 'request_id',
        'attrs': ['pet_name', 'species', 'reason', 'medical_details', 'request_date', 'status'],
        'attr_coords': [
            (760, 990), (760, 1050), (760, 1110),
            (950, 1170), (1140, 1050), (1140, 1110), (1140, 1170)
        ]
    },
    'RescueReport': {
        'x': 450, 'y': 1050, 'w': 180, 'h': 65,
        'pk': 'report_id',
        'attrs': ['species', 'description', 'location', 'report_date', 'status'],
        'attr_coords': [
            (280, 990), (280, 1050), (280, 1110),
            (450, 1170), (620, 1170), (620, 1110)
        ]
    },
    'PetPhoto': {
        'x': 900, 'y': 520, 'w': 160, 'h': 65,
        'pk': 'photo_id',
        'attrs': ['image', 'caption', 'uploaded_at'],
        'attr_coords': [
            (730, 470), (730, 530), (730, 590), (900, 420)
        ]
    },
    'PetHealth': {
        'x': 1300, 'y': 300, 'w': 160, 'h': 65,
        'pk': 'health_id',
        'attrs': ['record_type', 'description', 'treatment_date', 'next_checkup_date'],
        'attr_coords': [
            (1130, 250), (1130, 310), (1130, 370), (1300, 200), (1470, 250)
        ]
    },
    'AdoptionApplication': {
        'x': 2900, 'y': 1000, 'w': 210, 'h': 65,
        'pk': 'application_id',
        'attrs': ['application_date', 'reason', 'living_environment', 'status'],
        'attr_coords': [
            (2700, 920), (2700, 980), (2700, 1040),
            (2900, 1120), (3100, 920)
        ]
    },
    'AdoptionPayment': {
        'x': 3700, 'y': 1000, 'w': 190, 'h': 65,
        'pk': 'payment_id',
        'attrs': ['amount', 'payment_date', 'payment_method', 'payment_status', 'transaction_reference'],
        'attr_coords': [
            (3520, 920), (3520, 980), (3520, 1040),
            (3880, 920), (3880, 980), (3880, 1040)
        ]
    },
    'FollowUp': {
        'x': 2900, 'y': 1480, 'w': 170, 'h': 65,
        'pk': 'followup_id',
        'attrs': ['followup_date', 'health_status', 'notes', 'status', 'outcome', 'created_at'],
        'attr_coords': [
            (2710, 1420), (2710, 1480), (2710, 1540),
            (3090, 1420), (3090, 1480), (3090, 1540), (2900, 1600)
        ]
    },
    'Volunteer': {
        'x': 950, 'y': 2100, 'w': 170, 'h': 65,
        'pk': 'volunteer_id',
        'attrs': ['preference', 'skills', 'availability', 'contact', 'registration_date', 'status'],
        'attr_coords': [
            (760, 2040), (760, 2100), (760, 2160),
            (950, 2220), (1140, 2040), (1140, 2100), (1140, 2160)
        ]
    },
    'VolunteerAssignment': {
        'x': 500, 'y': 2550, 'w': 210, 'h': 65,
        'pk': 'assignment_id',
        'attrs': ['assigned_date', 'request_notes', 'admin_response_notes', 'completion_status'],
        'attr_coords': [
            (310, 2490), (310, 2550), (310, 2610),
            (500, 2670), (690, 2670)
        ]
    },
    'VolunteerActivity': {
        'x': 1200, 'y': 2550, 'w': 190, 'h': 65,
        'pk': 'activity_id',
        'attrs': ['title', 'category', 'description', 'activity_date', 'start_time', 'end_time', 'recurring_schedule', 'schedule_details', 'capacity', 'location', 'status'],
        'attr_coords': [
            (1200, 2400), # PK activity_id (top center)
            (1050, 2430), (970, 2480), (970, 2620), (1050, 2670),
            (1140, 2700), (1260, 2700),
            (1450, 2660), (1470, 2600), (1470, 2530), (1450, 2460),
            (1350, 2420)
        ]
    },
    'FundraisingCampaign': {
        'x': 1950, 'y': 2600, 'w': 220, 'h': 65,
        'pk': 'campaign_id',
        'attrs': ['title', 'description', 'target_amount', 'start_date', 'end_date', 'status'],
        'attr_coords': [
            (1750, 2540), (1750, 2600), (1750, 2660),
            (2150, 2540), (2150, 2600), (2150, 2660), (1950, 2720)
        ]
    },
    'Donation': {
        'x': 2500, 'y': 2250, 'w': 170, 'h': 65,
        'pk': 'donation_id',
        'attrs': ['donation_reference', 'donor_name', 'is_anonymous', 'amount', 'purpose', 'payment_method', 'transaction_reference', 'payment_status', 'donation_date'],
        'attr_coords': [
            (2310, 2180), (2310, 2240), (2310, 2300), (2310, 2360),
            (2690, 2180), (2690, 2240), (2690, 2300), (2690, 2360), (2500, 2370), (2500, 2130)
        ]
    },
    'Sponsorship': {
        'x': 3250, 'y': 2050, 'w': 180, 'h': 65,
        'pk': 'sponsorship_id',
        'attrs': ['sponsorship_reference', 'sponsor_name', 'is_anonymous', 'amount', 'frequency', 'payment_method', 'payment_status', 'transaction_reference', 'sponsorship_date', 'status'],
        'attr_coords': [
            (3050, 1980), (3050, 2040), (3050, 2100), (3050, 2160),
            (3450, 1980), (3450, 2040), (3450, 2100), (3450, 2160), (3250, 2180), (3250, 1920), (3250, 2240)
        ]
    }
}

# 22 Relationships Specification
RELATIONSHIPS = [
    {
        'id': 'R_HAS_PROFILE', 'name': 'HAS_PROFILE', 'x': 1740, 'y': 1500, 'w': 140, 'h': 65,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'UserProfile', 'c2': '1', 't2': True,
        'label': '1:1'
    },
    {
        'id': 'R_SUBMITS_SURRENDER', 'name': 'SUBMITS', 'x': 1480, 'y': 1260, 'w': 130, 'h': 60,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'SurrenderRequest', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_REPORTS_RESCUE', 'name': 'REPORTS', 'x': 1050, 'y': 1450, 'w': 130, 'h': 60,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'RescueReport', 'c2': 'N', 't2': False, # Guest reports allowed
        'label': '1:N (opt)'
    },
    {
        'id': 'R_HOUSES', 'name': 'HOUSES', 'x': 1750, 'y': 580, 'w': 130, 'h': 60,
        'e1': 'Shelter', 'c1': '1', 't1': False,
        'e2': 'Pet', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_RESULTS_SURRENDER', 'name': 'RESULTS_IN', 'x': 1220, 'y': 900, 'w': 140, 'h': 60,
        'e1': 'SurrenderRequest', 'c1': '1', 't1': False,
        'e2': 'Pet', 'c2': '1', 't2': False, # XOR intake
        'label': '1:1 (XOR)'
    },
    {
        'id': 'R_RESULTS_RESCUE', 'name': 'RESULTS_IN', 'x': 880, 'y': 850, 'w': 140, 'h': 60,
        'e1': 'RescueReport', 'c1': '1', 't1': False,
        'e2': 'Pet', 'c2': '1', 't2': False, # XOR intake
        'label': '1:1 (XOR)'
    },
    {
        'id': 'R_HAS_PHOTO', 'name': 'HAS', 'x': 1200, 'y': 620, 'w': 110, 'h': 55,
        'e1': 'Pet', 'c1': '1', 't1': False,
        'e2': 'PetPhoto', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_HAS_HEALTH', 'name': 'HAS', 'x': 1400, 'y': 520, 'w': 110, 'h': 55,
        'e1': 'Pet', 'c1': '1', 't1': False,
        'e2': 'PetHealth', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_SUBMITS_APP', 'name': 'SUBMITS', 'x': 2450, 'y': 1250, 'w': 130, 'h': 60,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'AdoptionApplication', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_RECEIVES_APP', 'name': 'RECEIVES', 'x': 2250, 'y': 860, 'w': 130, 'h': 60,
        'e1': 'Pet', 'c1': '1', 't1': False,
        'e2': 'AdoptionApplication', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_REGISTERS_VOL', 'name': 'REGISTERS_AS', 'x': 1450, 'y': 1800, 'w': 150, 'h': 65,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'Volunteer', 'c2': '1', 't2': True,
        'label': '1:1'
    },
    {
        'id': 'R_SUBMITS_ASSIGN', 'name': 'SUBMITS', 'x': 720, 'y': 2320, 'w': 130, 'h': 60,
        'e1': 'Volunteer', 'c1': '1', 't1': False,
        'e2': 'VolunteerAssignment', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_HAS_ASSIGN', 'name': 'HAS', 'x': 850, 'y': 2550, 'w': 110, 'h': 55,
        'e1': 'VolunteerActivity', 'c1': '1', 't1': False,
        'e2': 'VolunteerAssignment', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_RECEIVES_DONATION', 'name': 'RECEIVES', 'x': 2220, 'y': 2420, 'w': 130, 'h': 60,
        'e1': 'FundraisingCampaign', 'c1': '1', 't1': False,
        'e2': 'Donation', 'c2': 'N', 't2': False, # optional campaign
        'label': '1:N (opt)'
    },
    {
        'id': 'R_MAKES_DONATION', 'name': 'MAKES', 'x': 2280, 'y': 1880, 'w': 120, 'h': 55,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'Donation', 'c2': 'N', 't2': False, # guest donations allowed
        'label': '1:N (opt)'
    },
    {
        'id': 'R_MAKES_SPONSOR', 'name': 'MAKES', 'x': 2650, 'y': 1780, 'w': 120, 'h': 55,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'Sponsorship', 'c2': 'N', 't2': False, # guest sponsorships allowed
        'label': '1:N (opt)'
    },
    {
        'id': 'R_RECEIVES_SPONSOR', 'name': 'RECEIVES', 'x': 2400, 'y': 1400, 'w': 130, 'h': 60,
        'e1': 'Pet', 'c1': '1', 't1': False,
        'e2': 'Sponsorship', 'c2': 'N', 't2': False, # general welfare allowed
        'label': '1:N (opt)'
    },
    {
        'id': 'R_HAS_PAYMENT', 'name': 'HAS_PAYMENT', 'x': 3300, 'y': 1000, 'w': 150, 'h': 65,
        'e1': 'AdoptionApplication', 'c1': '1', 't1': False,
        'e2': 'AdoptionPayment', 'c2': '1', 't2': True,
        'label': '1:1 (opt app)'
    },
    {
        'id': 'R_INCURS', 'name': 'INCURS', 'x': 2320, 'y': 400, 'w': 120, 'h': 55,
        'e1': 'Shelter', 'c1': '1', 't1': False,
        'e2': 'ShelterExpense', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_HAS_APP_FOLLOWUP', 'name': 'HAS', 'x': 2900, 'y': 1240, 'w': 110, 'h': 55,
        'e1': 'AdoptionApplication', 'c1': '1', 't1': False,
        'e2': 'FollowUp', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_HAS_PET_FOLLOWUP', 'name': 'HAS', 'x': 2200, 'y': 1100, 'w': 110, 'h': 55,
        'e1': 'Pet', 'c1': '1', 't1': False,
        'e2': 'FollowUp', 'c2': 'N', 't2': True,
        'label': '1:N'
    },
    {
        'id': 'R_RECEIVES_NOTIF', 'name': 'RECEIVES', 'x': 2000, 'y': 1680, 'w': 130, 'h': 60,
        'e1': 'User', 'c1': '1', 't1': False,
        'e2': 'Notification', 'c2': 'N', 't2': True,
        'label': '1:N'
    }
]


def rect_intersection(cx, cy, w, h, target_x, target_y):
    dx = target_x - cx
    dy = target_y - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (w / 2.0) / abs(dx) if dx != 0 else 1e9
    sy = (h / 2.0) / abs(dy) if dy != 0 else 1e9
    scale = min(sx, sy)
    return cx + dx * scale, cy + dy * scale


def diamond_intersection(cx, cy, w, h, target_x, target_y):
    dx = target_x - cx
    dy = target_y - cy
    if dx == 0 and dy == 0:
        return cx, cy
    a = w / 2.0
    b = h / 2.0
    denom = (abs(dx) / a) + (abs(dy) / b)
    if denom == 0:
        return cx, cy
    t = 1.0 / denom
    return cx + dx * t, cy + dy * t


def ellipse_intersection(cx, cy, rx, ry, target_x, target_y):
    dx = target_x - cx
    dy = target_y - cy
    if dx == 0 and dy == 0:
        return cx, cy
    denom = math.sqrt((dx / rx)**2 + (dy / ry)**2)
    if denom == 0:
        return cx, cy
    t = 1.0 / denom
    return cx + dx * t, cy + dy * t


def build_svg():
    lines = []
    lines.append('<?xml version="1.0" encoding="UTF-8"?>')
    lines.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}">')
    lines.append('<defs>')
    lines.append('''
        <style>
            .title-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 38px; font-weight: 800; fill: #0B2545; }
            .subtitle-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 20px; font-weight: 500; fill: #475569; }
            .meta-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 16px; font-weight: 600; fill: #64748B; }
            .entity-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 19px; font-weight: 700; fill: #0B2545; text-anchor: middle; dominant-baseline: central; }
            .rel-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 14px; font-weight: 700; fill: #4A235A; text-anchor: middle; dominant-baseline: central; letter-spacing: 0.5px; }
            .attr-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 13.5px; font-weight: 500; fill: #1C2833; text-anchor: middle; dominant-baseline: central; }
            .pk-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 14px; font-weight: 700; fill: #7D6608; text-anchor: middle; dominant-baseline: central; }
            .card-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 16px; font-weight: 800; fill: #B03A2E; text-anchor: middle; dominant-baseline: central; }
            .legend-title { font-family: 'Segoe UI', Arial, sans-serif; font-size: 20px; font-weight: 700; fill: #1B4F72; }
            .legend-text { font-family: 'Segoe UI', Arial, sans-serif; font-size: 14px; font-weight: 500; fill: #2C3E50; dominant-baseline: central; }
            .group-label { font-family: 'Segoe UI', Arial, sans-serif; font-size: 18px; font-weight: 700; fill: #1B4F72; opacity: 0.85; }
            .note-title { font-family: 'Segoe UI', Arial, sans-serif; font-size: 14px; font-weight: 700; fill: #922B21; }
            .note-desc { font-family: 'Segoe UI', Arial, sans-serif; font-size: 12px; font-weight: 500; fill: #641E16; }
        </style>
        <filter id="card-shadow" x="-5%" y="-5%" width="110%" height="110%">
            <feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity="0.06"/>
        </filter>
        <filter id="shape-shadow" x="-5%" y="-5%" width="110%" height="110%">
            <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#000" flood-opacity="0.05"/>
        </filter>
    ''')
    lines.append('</defs>')

    # Background Canvas
    lines.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{PALETTE["bg"]}"/>')

    # Subtle Grid Lines
    lines.append('<g opacity="0.15">')
    for gx in range(0, WIDTH, 100):
        lines.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{HEIGHT}" stroke="#CBD5E1" stroke-width="1"/>')
    for gy in range(0, HEIGHT, 100):
        lines.append(f'<line x1="0" y1="{gy}" x2="{WIDTH}" y2="{gy}" stroke="#CBD5E1" stroke-width="1"/>')
    lines.append('</g>')

    # Functional Area Grouping Boxes (Subtle Visual Enclosures)
    GROUPS = [
        ('SHELTER &amp; CUSTODY SUBSYSTEM', 700, 160, 2340, 780),
        ('ANIMAL INTAKE &amp; RESCUE SUBSYSTEM', 150, 920, 1070, 360),
        ('USER &amp; SECURITY CORE', 1200, 1340, 920, 720),
        ('ADOPTION &amp; POST-CARE SUBSYSTEM', 2550, 880, 1500, 720),
        ('VOLUNTEER &amp; COMMUNITY OPERATIONS', 180, 1920, 1420, 820),
        ('FUNDRAISING, DONATION &amp; SPONSORSHIP SUBSYSTEM', 1650, 1980, 2400, 780),
    ]
    for gtitle, gx, gy, gw, gh in GROUPS:
        lines.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="20" ry="20" fill="{PALETTE["group_box"]}" stroke="{PALETTE["group_stroke"]}" stroke-width="2" stroke-dasharray="8,6"/>')
        lines.append(f'<text x="{gx + 25}" y="{gy + 32}" class="group-label">📁 {gtitle}</text>')

    # Title Banner Block
    lines.append('''
        <g transform="translate(100, 60)">
            <rect width="1400" height="95" rx="14" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.5" filter="url(#card-shadow)"/>
            <text x="30" y="42" class="title-text">PAWFECT HOME – CHEN NOTATION ENTITY RELATIONSHIP DIAGRAM</text>
            <text x="32" y="74" class="subtitle-text">Master Conceptual Database Model (MSc Data Science DBMS Specification) · 19 Entities · 22 Conceptual Relationships</text>
        </g>
    ''')

    # Draw Relationship Lines First (Background layer)
    lines.append('<!-- Relationships Connector Lines -->')
    lines.append('<g>')

    for rel in RELATIONSHIPS:
        rx, ry, rw, rh = rel['x'], rel['y'], rel['w'], rel['h']
        e1 = ENTITIES[rel['e1']]
        e2 = ENTITIES[rel['e2']]

        # Connection 1: Entity 1 to Rel Diamond
        e1_x, e1_y = rect_intersection(e1['x'], e1['y'], e1['w'], e1['h'], rx, ry)
        r1_x, r1_y = diamond_intersection(rx, ry, rw, rh, e1['x'], e1['y'])

        if rel['t1']: # Total participation (double line)
            dx = r1_x - e1_x
            dy = r1_y - e1_y
            length = math.hypot(dx, dy)
            if length > 0:
                nx = -dy / length * 3
                ny = dx / length * 3
                lines.append(f'<line x1="{e1_x + nx:.1f}" y1="{e1_y + ny:.1f}" x2="{r1_x + nx:.1f}" y2="{r1_y + ny:.1f}" stroke="{PALETTE["line"]}" stroke-width="2"/>')
                lines.append(f'<line x1="{e1_x - nx:.1f}" y1="{e1_y - ny:.1f}" x2="{r1_x - nx:.1f}" y2="{r1_y - ny:.1f}" stroke="{PALETTE["line"]}" stroke-width="2"/>')
        else: # Partial participation (single line)
            lines.append(f'<line x1="{e1_x:.1f}" y1="{e1_y:.1f}" x2="{r1_x:.1f}" y2="{r1_y:.1f}" stroke="{PALETTE["line"]}" stroke-width="2"/>')

        # Cardinality Badge 1
        mid1_x = e1_x + (r1_x - e1_x) * 0.32
        mid1_y = e1_y + (r1_y - e1_y) * 0.32
        lines.append(f'<circle cx="{mid1_x:.1f}" cy="{mid1_y:.1f}" r="13" fill="{PALETTE["badge_fill"]}" stroke="{PALETTE["badge_stroke"]}" stroke-width="1.5"/>')
        lines.append(f'<text x="{mid1_x:.1f}" y="{mid1_y:.1f}" class="card-text">{rel["c1"]}</text>')

        # Connection 2: Entity 2 to Rel Diamond
        e2_x, e2_y = rect_intersection(e2['x'], e2['y'], e2['w'], e2['h'], rx, ry)
        r2_x, r2_y = diamond_intersection(rx, ry, rw, rh, e2['x'], e2['y'])

        if rel['t2']: # Total participation (double line)
            dx = r2_x - e2_x
            dy = r2_y - e2_y
            length = math.hypot(dx, dy)
            if length > 0:
                nx = -dy / length * 3
                ny = dx / length * 3
                lines.append(f'<line x1="{e2_x + nx:.1f}" y1="{e2_y + ny:.1f}" x2="{r2_x + nx:.1f}" y2="{r2_y + ny:.1f}" stroke="{PALETTE["line"]}" stroke-width="2"/>')
                lines.append(f'<line x1="{e2_x - nx:.1f}" y1="{e2_y - ny:.1f}" x2="{r2_x - nx:.1f}" y2="{r2_y - ny:.1f}" stroke="{PALETTE["line"]}" stroke-width="2"/>')
        else: # Partial participation (single line)
            lines.append(f'<line x1="{e2_x:.1f}" y1="{e2_y:.1f}" x2="{r2_x:.1f}" y2="{r2_y:.1f}" stroke="{PALETTE["line"]}" stroke-width="2"/>')

        # Cardinality Badge 2
        mid2_x = e2_x + (r2_x - e2_x) * 0.32
        mid2_y = e2_y + (r2_y - e2_y) * 0.32
        lines.append(f'<circle cx="{mid2_x:.1f}" cy="{mid2_y:.1f}" r="13" fill="{PALETTE["badge_fill"]}" stroke="{PALETTE["badge_stroke"]}" stroke-width="1.5"/>')
        lines.append(f'<text x="{mid2_x:.1f}" y="{mid2_y:.1f}" class="card-text">{rel["c2"]}</text>')

    lines.append('</g>')

    # Connect Attribute Ovals to Entities
    lines.append('<!-- Attribute Connector Lines -->')
    lines.append('<g stroke="#7F8C8D" stroke-width="1.5">')
    for ename, ent in ENTITIES.items():
        ex, ey, ew, eh = ent['x'], ent['y'], ent['w'], ent['h']
        all_attrs = [ent['pk']] + ent['attrs']
        for i, attr in enumerate(all_attrs):
            if i < len(ent['attr_coords']):
                ax, ay = ent['attr_coords'][i]
            else:
                ax, ay = ex + 120, ey + 120
            # From entity edge to attribute oval edge
            ei_x, ei_y = rect_intersection(ex, ey, ew, eh, ax, ay)
            ai_x, ai_y = ellipse_intersection(ax, ay, 65, 20, ex, ey)
            lines.append(f'<line x1="{ei_x:.1f}" y1="{ei_y:.1f}" x2="{ai_x:.1f}" y2="{ai_y:.1f}"/>')
    lines.append('</g>')

    # Draw Attribute Ovals
    lines.append('<!-- Attribute Ovals -->')
    lines.append('<g>')
    for ename, ent in ENTITIES.items():
        ex, ey = ent['x'], ent['y']
        all_attrs = [(ent['pk'], True)] + [(a, False) for a in ent['attrs']]
        for i, (attr_name, is_pk) in enumerate(all_attrs):
            if i < len(ent['attr_coords']):
                ax, ay = ent['attr_coords'][i]
            else:
                ax, ay = ex + 120, ey + 120

            # Dynamic oval size based on text length
            text_len = len(attr_name)
            oval_rx = max(55, int(text_len * 4.6) + 14)
            oval_ry = 20

            fill = PALETTE['pk_fill'] if is_pk else PALETTE['attr_fill']
            stroke = PALETTE['pk_stroke'] if is_pk else PALETTE['attr_stroke']
            swidth = '2.2' if is_pk else '1.4'

            lines.append(f'<ellipse cx="{ax}" cy="{ay}" rx="{oval_rx}" ry="{oval_ry}" fill="{fill}" stroke="{stroke}" stroke-width="{swidth}" filter="url(#shape-shadow)"/>')

            if is_pk:
                lines.append(f'<text x="{ax}" y="{ay}" class="pk-text"><tspan text-decoration="underline">{attr_name}</tspan></text>')
                text_hw = max(14, int(len(attr_name) * 4.3) + 2)
                line_y = ay + 8.5
                lines.append(f'<line x1="{ax - text_hw}" y1="{line_y:.1f}" x2="{ax + text_hw}" y2="{line_y:.1f}" stroke="{PALETTE["pk_text"]}" stroke-width="2.0" stroke-linecap="round"/>')
            else:
                lines.append(f'<text x="{ax}" y="{ay}" class="attr-text">{attr_name}</text>')
    lines.append('</g>')

    # Draw Relationship Diamonds
    lines.append('<!-- Relationship Diamonds -->')
    lines.append('<g>')
    for rel in RELATIONSHIPS:
        rx, ry, rw, rh = rel['x'], rel['y'], rel['w'], rel['h']
        half_w = rw / 2.0
        half_h = rh / 2.0
        pts = f"{rx},{ry - half_h} {rx + half_w},{ry} {rx},{ry + half_h} {rx - half_w},{ry}"
        lines.append(f'<polygon points="{pts}" fill="{PALETTE["rel_fill"]}" stroke="{PALETTE["rel_stroke"]}" stroke-width="2.2" filter="url(#shape-shadow)"/>')
        lines.append(f'<text x="{rx}" y="{ry}" class="rel-text">{rel["name"]}</text>')
    lines.append('</g>')

    # Draw Entity Rectangles (Top shape layer)
    lines.append('<!-- Entity Rectangles -->')
    lines.append('<g>')
    for ename, ent in ENTITIES.items():
        ex, ey, ew, eh = ent['x'], ent['y'], ent['w'], ent['h']
        rx_pos = ex - ew / 2.0
        ry_pos = ey - eh / 2.0

        # Normal Strong Entity Rectangle
        lines.append(f'<rect x="{rx_pos}" y="{ry_pos}" width="{ew}" height="{eh}" rx="8" ry="8" fill="{PALETTE["entity_fill"]}" stroke="{PALETTE["entity_stroke"]}" stroke-width="2.5" filter="url(#card-shadow)"/>')
        lines.append(f'<text x="{ex}" y="{ey}" class="entity-text">{ename}</text>')
    lines.append('</g>')

    # Critical Business Rules & Annotations
    lines.append('<!-- Special Constraints & Annotations -->')
    # 1. XOR Annotation for Pet Intake
    lines.append('''
        <g transform="translate(1000, 780)">
            <rect width="250" height="60" rx="8" fill="#FDF2E9" stroke="#E67E22" stroke-width="2" stroke-dasharray="6,4" filter="url(#card-shadow)"/>
            <text x="125" y="24" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12.5" font-weight="800" fill="#B9770E">EXCLUSIVE-OR [XOR] INTAKE</text>
            <text x="125" y="44" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="11" font-weight="600" fill="#7E5109">Pet.intake_source = Surrender ⊻ Rescue</text>
            <line x1="30" y1="0" x2="-60" y2="50" stroke="#E67E22" stroke-width="1.8" stroke-dasharray="4,3"/>
            <line x1="220" y1="0" x2="260" y2="70" stroke="#E67E22" stroke-width="1.8" stroke-dasharray="4,3"/>
        </g>
    ''')

    # 2. FollowUp Integrity Annotation
    lines.append('''
        <g transform="translate(2450, 1160)">
            <rect width="260" height="55" rx="8" fill="#FADBD8" stroke="#CB4335" stroke-width="1.8" stroke-dasharray="6,4" filter="url(#card-shadow)"/>
            <text x="130" y="22" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="800" fill="#922B21">DATABASE INTEGRITY CONSTRAINT</text>
            <text x="130" y="40" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="11" font-weight="600" fill="#78281F">FollowUp.pet == FollowUp.application.pet</text>
        </g>
    ''')

    # 3. VolunteerAssignment Associative Entity Annotation
    lines.append('''
        <g transform="translate(560, 2220)">
            <rect width="280" height="55" rx="8" fill="#E8F8F5" stroke="#16A085" stroke-width="1.8" stroke-dasharray="6,4" filter="url(#card-shadow)"/>
            <text x="140" y="22" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="800" fill="#117864">ASSOCIATIVE ENTITY RESOLUTION</text>
            <text x="140" y="40" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="11" font-weight="600" fill="#0E6251">Resolves M:N (Volunteer ↔ Activity) · Unique</text>
        </g>
    ''')

    # Academic Legend (Top-Right)
    lines.append('''
        <g transform="translate(3050, 60)">
            <rect width="1050" height="240" rx="14" fill="#FFFFFF" stroke="#1B4F72" stroke-width="2.2" filter="url(#card-shadow)"/>
            <text x="30" y="38" class="legend-title">FORMAL CHEN NOTATION SPECIFICATION &amp; CONVENTIONS</text>
            <line x1="30" y1="52" x2="1020" y2="52" stroke="#E2E8F0" stroke-width="1.5"/>

            <!-- Entity Symbol -->
            <rect x="40" y="75" width="100" height="40" rx="6" fill="#EBF3FA" stroke="#1B4F72" stroke-width="2"/>
            <text x="90" y="95" text-anchor="middle" dominant-baseline="central" font-family="'Segoe UI', sans-serif" font-size="13" font-weight="700" fill="#0B2545">ENTITY</text>
            <text x="160" y="95" class="legend-text">Regular Entity Set (18 Custom Models + Django User)</text>

            <!-- Relationship Symbol -->
            <polygon points="90,135 140,155 90,175 40,155" fill="#F5EEF8" stroke="#6C3483" stroke-width="2"/>
            <text x="90" y="155" text-anchor="middle" dominant-baseline="central" font-family="'Segoe UI', sans-serif" font-size="11" font-weight="700" fill="#4A235A">REL</text>
            <text x="160" y="155" class="legend-text">Relationship Diamond (Connects participating entity sets)</text>

            <!-- Attribute Symbol -->
            <ellipse cx="90" cy="205" rx="50" ry="18" fill="#FDFEFE" stroke="#5D6D7E" stroke-width="1.5"/>
            <text x="90" y="205" text-anchor="middle" dominant-baseline="central" font-family="'Segoe UI', sans-serif" font-size="12" fill="#1C2833">attribute</text>
            <text x="160" y="205" class="legend-text">Descriptive Attribute (Ovals connected to entity)</text>

            <!-- Column 2 of Legend -->
            <!-- Primary Key Symbol -->
            <ellipse cx="610" cy="95" rx="50" ry="18" fill="#FEF9E7" stroke="#B7950B" stroke-width="2"/>
            <text x="610" y="95" text-anchor="middle" dominant-baseline="central" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#7D6608"><tspan text-decoration="underline">primary_key</tspan></text>
            <text x="680" y="95" class="legend-text">Primary Key Attribute (Strictly Underlined)</text>

            <!-- Participation Lines -->
            <line x1="560" y1="150" x2="660" y2="150" stroke="#2C3E50" stroke-width="2"/>
            <text x="680" y="150" class="legend-text">Single Line = Partial Participation (Optional relationship)</text>

            <line x1="560" y1="198" x2="660" y2="198" stroke="#2C3E50" stroke-width="2"/>
            <line x1="560" y1="204" x2="660" y2="204" stroke="#2C3E50" stroke-width="2"/>
            <text x="680" y="201" class="legend-text">Double Line = Total Participation (Mandatory relationship)</text>
        </g>
    ''')

    lines.append('</svg>')
    return '\n'.join(lines)


def build_drawio_xml():
    """Generates an editable Diagrams.net / Draw.io XML document."""
    root = ET.Element('mxfile', host="app.diagrams.net", modified="2026-11-30T19:30:00.000Z", agent="PawfectHomeAgent", version="21.0.0", type="device")
    diagram = ET.SubElement(root, 'diagram', id="PawfectHomeERD", name="Pawfect Home Chen ER Diagram")
    mxGraphModel = ET.SubElement(diagram, 'mxGraphModel', dx="1800", dy="1200", grid="1", gridSize="10", guides="1", tooltips="1", connect="1", arrows="1", fold="1", page="1", pageScale="1", pageWidth="4200", pageHeight="3000", math="0", shadow="0")
    root_cell = ET.SubElement(mxGraphModel, 'root')
    
    ET.SubElement(root_cell, 'mxCell', id="0")
    ET.SubElement(root_cell, 'mxCell', id="1", parent="0")

    cell_id = 100

    # Entities
    entity_cells = {}
    for ename, ent in ENTITIES.items():
        cell_id += 1
        eid = f"entity_{ename}"
        entity_cells[ename] = eid
        ex, ey, ew, eh = ent['x'], ent['y'], ent['w'], ent['h']
        x = ex - ew // 2
        y = ey - eh // 2
        style = "rounded=0;whiteSpace=wrap;html=1;fillColor=#EBF3FA;strokeColor=#1B4F72;strokeWidth=2.5;fontFamily=Segoe UI;fontSize=17;fontStyle=1;fontColor=#0B2545;"
        c = ET.SubElement(root_cell, 'mxCell', id=eid, value=ename, style=style, vertex="1", parent="1")
        ET.SubElement(c, 'mxGeometry', x=str(x), y=str(y), width=str(ew), height=str(eh), **{'as': 'geometry'})

        # Attributes
        all_attrs = [(ent['pk'], True)] + [(a, False) for a in ent['attrs']]
        for i, (attr_name, is_pk) in enumerate(all_attrs):
            cell_id += 1
            aid = f"attr_{ename}_{attr_name}"
            if i < len(ent['attr_coords']):
                ax, ay = ent['attr_coords'][i]
            else:
                ax, ay = ex + 120, ey + 120
            aw = max(110, len(attr_name) * 9 + 20)
            ah = 40
            oval_x = ax - aw // 2
            oval_y = ay - ah // 2
            
            if is_pk:
                astyle = "ellipse;whiteSpace=wrap;html=1;fillColor=#FEF9E7;strokeColor=#B7950B;strokeWidth=2;fontFamily=Segoe UI;fontSize=13;fontStyle=5;fontColor=#7D6608;"
                label_val = f"<u><b>{attr_name}</b></u>"
            else:
                astyle = "ellipse;whiteSpace=wrap;html=1;fillColor=#FDFEFE;strokeColor=#5D6D7E;strokeWidth=1.5;fontFamily=Segoe UI;fontSize=12.5;fontColor=#1C2833;"
                label_val = attr_name

            acell = ET.SubElement(root_cell, 'mxCell', id=aid, value=label_val, style=astyle, vertex="1", parent="1")
            ET.SubElement(acell, 'mxGeometry', x=str(oval_x), y=str(oval_y), width=str(aw), height=str(ah), **{'as': 'geometry'})

            # Edge from entity to attribute
            cell_id += 1
            edge_id = f"edge_attr_{ename}_{attr_name}"
            estyle = "endArrow=none;html=1;strokeColor=#7F8C8D;strokeWidth=1.5;rounded=0;"
            ecell = ET.SubElement(root_cell, 'mxCell', id=edge_id, value="", style=estyle, edge="1", source=eid, target=aid, parent="1")
            ET.SubElement(ecell, 'mxGeometry', relative="1", **{'as': 'geometry'})

    # Relationships
    for rel in RELATIONSHIPS:
        cell_id += 1
        rid = rel['id']
        rx, ry, rw, rh = rel['x'], rel['y'], rel['w'], rel['h']
        x = rx - rw // 2
        y = ry - rh // 2
        rstyle = "rhombus;whiteSpace=wrap;html=1;fillColor=#F5EEF8;strokeColor=#6C3483;strokeWidth=2.2;fontFamily=Segoe UI;fontSize=13;fontStyle=1;fontColor=#4A235A;"
        rcell = ET.SubElement(root_cell, 'mxCell', id=rid, value=rel['name'], style=rstyle, vertex="1", parent="1")
        ET.SubElement(rcell, 'mxGeometry', x=str(x), y=str(y), width=str(rw), height=str(rh), **{'as': 'geometry'})

        # Connector 1
        cell_id += 1
        c1_style = "endArrow=none;html=1;strokeColor=#2C3E50;strokeWidth=2;rounded=0;" if not rel['t1'] else "endArrow=none;html=1;strokeColor=#2C3E50;strokeWidth=3.5;rounded=0;"
        c1_edge = ET.SubElement(root_cell, 'mxCell', id=f"c1_{rid}", value=rel['c1'], style=c1_style + "fontSize=15;fontStyle=1;fontColor=#B03A2E;", edge="1", source=entity_cells[rel['e1']], target=rid, parent="1")
        ET.SubElement(c1_edge, 'mxGeometry', relative="1", **{'as': 'geometry'})

        # Connector 2
        cell_id += 1
        c2_style = "endArrow=none;html=1;strokeColor=#2C3E50;strokeWidth=2;rounded=0;" if not rel['t2'] else "endArrow=none;html=1;strokeColor=#2C3E50;strokeWidth=3.5;rounded=0;"
        c2_edge = ET.SubElement(root_cell, 'mxCell', id=f"c2_{rid}", value=rel['c2'], style=c2_style + "fontSize=15;fontStyle=1;fontColor=#B03A2E;", edge="1", source=entity_cells[rel['e2']], target=rid, parent="1")
        ET.SubElement(c2_edge, 'mxGeometry', relative="1", **{'as': 'geometry'})

    return ET.tostring(root, encoding='utf-8', xml_declaration=True).decode('utf-8')


def convert_svg_to_png():
    """Converts the SVG file to high-resolution PNG using Chrome/Edge headless with an exact-fit HTML wrapper."""
    import tempfile
    chrome_path = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    edge_path = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

    browser_bin = chrome_path if os.path.exists(chrome_path) else edge_path

    if not os.path.exists(browser_bin):
        print(f"No headless browser found. SVG saved at {SVG_PATH}")
        return False

    with open(SVG_PATH, 'r', encoding='utf-8') as f:
        svg_content = f.read()

    # Create HTML wrapper for 100% margin-free, pixel-perfect rasterization
    html_content = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0 !important;
    padding: 0 !important;
    width: {WIDTH}px !important;
    height: {HEIGHT}px !important;
    overflow: hidden !important;
    background-color: #FFFFFF !important;
  }}
  svg {{
    display: block !important;
    width: {WIDTH}px !important;
    height: {HEIGHT}px !important;
  }}
</style>
</head>
<body>
{svg_content}
</body>
</html>
"""
    temp_dir = tempfile.mkdtemp()
    temp_html_path = os.path.join(temp_dir, 'render_wrapper.html')
    with open(temp_html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    file_url = 'file:///' + temp_html_path.replace('\\', '/')

    cmd = [
        browser_bin,
        '--headless=new',
        '--disable-gpu',
        '--no-sandbox',
        '--disable-extensions',
        f'--user-data-dir={temp_dir}',
        f'--window-size={WIDTH},{HEIGHT}',
        '--default-background-color=ffffffff',
        f'--screenshot={PNG_PATH}',
        file_url
    ]
    print(f"Running headless browser to render PNG: {browser_bin}")
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        # Clean up temporary html file
        try:
            if os.path.exists(temp_html_path):
                os.remove(temp_html_path)
        except Exception:
            pass

        if os.path.exists(PNG_PATH) and os.path.getsize(PNG_PATH) > 0:
            print(f"[OK] Successfully generated high-resolution PNG ({os.path.getsize(PNG_PATH)} bytes)")
            return True
        else:
            print(f"Browser screenshot failed. Return code: {res.returncode}, STDERR: {res.stderr}")
            return False
    except Exception as e:
        print(f"Exception during screenshot: {e}")
        return False


def main():
    print("Generating Pawfect Home Chen ER Diagram...")
    
    # 1. Generate SVG
    svg_content = build_svg()
    with open(SVG_PATH, 'w', encoding='utf-8') as f:
        f.write(svg_content)
    print(f"[OK] SVG generated: {SVG_PATH} ({len(svg_content)} chars)")

    # 2. Generate Draw.io
    drawio_content = build_drawio_xml()
    with open(DRAWIO_PATH, 'w', encoding='utf-8') as f:
        f.write(drawio_content)
    print(f"[OK] Draw.io XML generated: {DRAWIO_PATH} ({len(drawio_content)} chars)")

    # 3. Generate High-Res PNG
    convert_svg_to_png()

    print("Generation complete!")


if __name__ == '__main__':
    main()
