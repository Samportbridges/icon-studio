"""界面配色与样式表。"""

ACCENT = "#2F6BFF"
ACCENT_DARK = "#1F53D6"

QSS = """
* { font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; }

QWidget#Root { background: #F4F6FA; }

QFrame#Sidebar {
    background: #FFFFFF;
    border-right: 1px solid #E6EAF2;
}

QLabel#BrandTitle { color: #101828; font-size: 17px; font-weight: 700; }
QLabel#BrandSub  { color: #8A94A6; font-size: 11px; }
QLabel#Version   { color: #A6B0C0; font-size: 11px; }

QPushButton#NavButton {
    text-align: left;
    padding: 10px 14px;
    border: none;
    border-radius: 8px;
    color: #4A5568;
    font-size: 13px;
    background: transparent;
}
QPushButton#NavButton:hover { background: #F0F4FF; color: #1B2430; }
QPushButton#NavButton:checked {
    background: #E9F0FF;
    color: #1F53D6;
    font-weight: 600;
}

QLabel#PageTitle { color: #101828; font-size: 22px; font-weight: 700; }
QLabel#PageDesc  { color: #77839A; font-size: 12px; }
QLabel#SectionTitle { color: #101828; font-size: 13px; font-weight: 600; }
QLabel#Hint { color: #8A94A6; font-size: 11px; }
QLabel#StepNo {
    color: #FFFFFF; background: #2F6BFF;
    border-radius: 10px; min-width: 20px; max-width: 20px;
    min-height: 20px; max-height: 20px;
    font-size: 11px; font-weight: 700;
}

QFrame#Card {
    background: #FFFFFF;
    border: 1px solid #E6EAF2;
    border-radius: 12px;
}

QFrame#DropZone {
    background: #FAFBFF;
    border: 1.5px dashed #C9D3E6;
    border-radius: 10px;
}
QFrame#DropZone[active="true"] {
    background: #EEF3FF;
    border-color: #2F6BFF;
}
QLabel#DropTitle { color: #33415C; font-size: 13px; font-weight: 600; }
QLabel#DropHint  { color: #8A94A6; font-size: 11px; }

QListWidget#TargetList {
    background: #FFFFFF;
    border: 1px solid #E6EAF2;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget#TargetList::item {
    padding: 6px;
    border-radius: 6px;
    color: #33415C;
}
QListWidget#TargetList::item:selected { background: #E9F0FF; color: #1F53D6; }

QPlainTextEdit#Log {
    background: #FBFCFE;
    border: 1px solid #E6EAF2;
    border-radius: 8px;
    color: #55627A;
    font-family: "Consolas", "Microsoft YaHei UI", monospace;
    font-size: 11px;
    padding: 8px;
}

QPushButton#Primary {
    background: #2F6BFF;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 10px 22px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#Primary:hover { background: #1F53D6; }
QPushButton#Primary:pressed { background: #1745B4; }
QPushButton#Primary:disabled { background: #B9CBF5; color: #F2F5FF; }

QPushButton#Ghost {
    background: #FFFFFF;
    color: #33415C;
    border: 1px solid #D8DFEC;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
}
QPushButton#Ghost:hover { border-color: #2F6BFF; color: #1F53D6; }
QPushButton#Ghost:disabled { color: #B3BCCB; border-color: #E6EAF2; }

QPushButton#Danger {
    background: #FFFFFF;
    color: #D93B3B;
    border: 1px solid #F2C9C9;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
}
QPushButton#Danger:hover { background: #FFF5F5; border-color: #E5484D; }

QFrame#ModeCard {
    background: #FFFFFF;
    border: 1.5px solid #E1E7F2;
    border-radius: 10px;
}
QFrame#ModeCard:hover { border-color: #B7C8EE; }
QFrame#ModeCard[checked="true"] {
    background: #F3F7FF;
    border-color: #2F6BFF;
}
QLabel#ModeTitle { color: #101828; font-size: 13px; font-weight: 600; }
QLabel#ModeDesc  { color: #7A869C; font-size: 11px; }
QLabel#ModeBadge {
    color: #2F6BFF; background: #E9F0FF;
    border-radius: 4px; padding: 1px 6px; font-size: 10px;
}
QLabel#ModeBadgeDanger {
    color: #D93B3B; background: #FFECEC;
    border-radius: 4px; padding: 1px 6px; font-size: 10px;
}

QFrame#SwatchBar { background: transparent; border: none; }

QPushButton#Swatch {
    border: none;
    border-radius: 7px;
}
QPushButton#Swatch[selected="true"] { border: 2px solid #101828; }

QLineEdit {
    border: 1px solid #D8DFEC;
    border-radius: 8px;
    padding: 7px 10px;
    background: #FFFFFF;
    color: #33415C;
    font-size: 12px;
}
QLineEdit:focus { border-color: #2F6BFF; }

QComboBox {
    border: 1px solid #D8DFEC;
    border-radius: 8px;
    padding: 6px 10px;
    background: #FFFFFF;
    color: #33415C;
    font-size: 12px;
    min-height: 20px;
}
QComboBox:hover { border-color: #2F6BFF; }
QComboBox:focus { border-color: #2F6BFF; }
QComboBox::drop-down {
    border: none;
    width: 18px;
    background: transparent;
}
QComboBox QAbstractItemView {
    border: 1px solid #D8DFEC;
    background: #FFFFFF;
    color: #33415C;
    selection-background-color: #EAF0FF;
    selection-color: #1F53D6;
    outline: none;
    padding: 4px;
}

QLabel#PreviewCanvas {
    background: #FAFBFF;
    border: 1px solid #E6EAF2;
    border-radius: 10px;
}

QLabel#StatusOk   { color: #157F3C; font-size: 12px; }
QLabel#StatusErr  { color: #D93B3B; font-size: 12px; }
QLabel#StatusInfo { color: #77839A; font-size: 12px; }

QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }

QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }
QScrollBar::handle:vertical { background: #D5DDEC; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #BCC8DD; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QCheckBox { color: #4A5568; font-size: 12px; spacing: 6px; }
QCheckBox::indicator {
    width: 15px; height: 15px;
    border: 1px solid #C8D1E0;
    border-radius: 4px;
    background: #FFFFFF;
}
QCheckBox::indicator:hover { border-color: #2F6BFF; }
QCheckBox::indicator:checked {
    background: #2F6BFF;
    border-color: #2F6BFF;
    image: none;
}

QToolTip {
    background: #FFFFFF;
    color: #33415C;
    border: 1px solid #D8DFEC;
    padding: 6px;
}
"""
