#!/usr/bin/env python3
"""writes every port under ports/ from the palettes

the --check flag used in CI to fail the job if a port falls out of date
"""

import argparse
import pathlib
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ANSI = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
HEADER = "DO NOT EDIT: generated from palettes/{file} by scripts/generate.py"


def load(name):
    base = tomllib.loads((ROOT / "palettes/callie.toml").read_text())
    if name == "callie":
        return base

    own = tomllib.loads((ROOT / f"palettes/{name}.toml").read_text())
    return {
        section: {**base.get(section, {}), **own.get(section, {})}
        for section in base.keys() | own.keys()
    }


class Theme:
    def __init__(self, name):
        self.name = name
        self.file = f"{name}.toml"

        data = load(name)
        self.title = data["theme"]["name"]
        self.variant = data["theme"]["variant"]
        self.colors = data["colors"]
        self.terminal = data["terminal"]
        self.normal = [self.terminal[c] for c in ANSI]
        self.bright = [self.terminal[f"bright-{c}"] for c in ANSI]

    @property
    def fg(self):
        # softer colors for terminals
        return self.terminal.get("foreground", self.colors["text"])

    @property
    def bg(self):
        return self.colors["background"]

    @property
    def cursor(self):
        return self.colors["accent"]

    @property
    def cursor_text(self):
        return self.colors["accent-text"]

    @property
    def selection(self):
        return self.terminal["selection"]


def rgb(color):
    return ",".join(str(int(color[i : i + 2], 16)) for i in (1, 3, 5))


def mix(a, b, amount):
    """a moved toward b by amount (sRGB), for tinted backgrounds"""
    pa = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    pz = zip(pa, pb)

    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in pz)


def roles(t):
    """defines some color to text relationships"""
    c, term = t.colors, t.terminal

    return {
        "fg": t.fg,
        "bg": t.bg,
        "muted": c["text-muted"],
        "faint": c["text-faint"],
        "surface": c["surface"],
        "surface_alt": c["surface-alt"],
        "border": c["border"],
        "hairline": c["hairline"],
        "edge": c["edge"],
        "accent": c["accent"],
        "accent_text": c["accent-text"],
        "accent_edge": c["accent-edge"],
        "selection": t.selection,
        "red": term["red"],
        "green": term["green"],
        "yellow": term["yellow"],
        "blue": term["blue"],
        "magenta": term["magenta"],
        "cyan": term["cyan"],
        "comment": term["bright-black"],
        "added_bg": mix(t.bg, term["green"], 0.16),
        "removed_bg": mix(t.bg, term["red"], 0.16),
        "changed_bg": mix(t.bg, term["blue"], 0.14),
        "added_hl": mix(t.bg, term["green"], 0.32),
        "removed_hl": mix(t.bg, term["red"], 0.32),
    }


def kitty(t):
    lines = [
        "# vim:ft=kitty",
        f"# {t.title}: {HEADER.format(file=t.file)}",
        "",
        f"foreground {t.fg}",
        f"background {t.bg}",
        f"selection_foreground {t.fg}",
        f"selection_background {t.selection}",
        f"cursor {t.cursor}",
        f"cursor_text_color {t.cursor_text}",
        f"url_color {t.cursor}",
        f"active_border_color {t.colors['accent']}",
        f"inactive_border_color {t.colors['border']}",
        f"bell_border_color {t.terminal['yellow']}",
        f"active_tab_foreground {t.cursor_text}",
        f"active_tab_background {t.colors['accent']}",
        f"inactive_tab_foreground {t.colors['text-muted']}",
        f"inactive_tab_background {t.colors['surface-alt']}",
        f"tab_bar_background {t.colors['edge']}",
        f"mark1_foreground {t.bg}",
        f"mark1_background {t.terminal['blue']}",
        f"mark2_foreground {t.bg}",
        f"mark2_background {t.terminal['magenta']}",
        f"mark3_foreground {t.bg}",
        f"mark3_background {t.terminal['cyan']}",
        "",
    ]

    lines += [f"color{i} {c}" for i, c in enumerate(t.normal + t.bright)]
    return {f"kitty/{t.name}.conf": "\n".join(lines) + "\n"}


def konsole(t):
    out = [
        f"# {HEADER.format(file=t.file)}",
        "",
        "[General]",
        f"Description={t.title}",
        "Opacity=1",
        "Wallpaper=",
        "",
    ]

    def section(name, color):
        out.extend([f"[{name}]", f"Color={rgb(color)}", ""])

    section("Background", t.bg)
    section("BackgroundFaint", t.bg)
    section("BackgroundIntense", t.bg)
    for i, (normal, bright) in enumerate(zip(t.normal, t.bright)):
        section(f"Color{i}", normal)
        section(f"Color{i}Faint", normal)
        section(f"Color{i}Intense", bright)
    section("Foreground", t.fg)
    section("ForegroundFaint", t.colors["text-muted"])
    section("ForegroundIntense", t.fg)
    file = t.title.replace(" ", "")
    return {f"konsole/{file}.colorscheme": "\n".join(out).rstrip() + "\n"}


def ghostty(t):
    lines = [f"# {HEADER.format(file=t.file)}"]
    lines += [f"palette = {i}={c}" for i, c in enumerate(t.normal + t.bright)]
    lines += [
        f"background = {t.bg}",
        f"foreground = {t.fg}",
        f"cursor-color = {t.cursor}",
        f"cursor-text = {t.cursor_text}",
        f"selection-background = {t.selection}",
        f"selection-foreground = {t.fg}",
    ]
    return {f"ghostty/{t.title}": "\n".join(lines) + "\n"}


def alacritty(t):
    def table(name, colors):
        zipped = zip(ANSI, colors)
        return [f"[colors.{name}]"] + [f'{c} = "{v}"' for c, v in zipped] + [""]

    lines = [
        f"# {t.title}: {HEADER.format(file=t.file)}",
        "",
        "[colors.primary]",
        f'background = "{t.bg}"',
        f'foreground = "{t.fg}"',
        "",
        "[colors.cursor]",
        f'text = "{t.cursor_text}"',
        f'cursor = "{t.cursor}"',
        "",
        "[colors.selection]",
        f'text = "{t.fg}"',
        f'background = "{t.selection}"',
        "",
    ]
    lines += table("normal", t.normal) + table("bright", t.bright)
    return {f"alacritty/{t.name}.toml": "\n".join(lines).rstrip() + "\n"}


def foot(t):
    bare = lambda c: c.lstrip("#")  # noqa: E731
    lines = [
        f"# {t.title}: {HEADER.format(file=t.file)}",
        "",
        "[colors]",
        f"foreground={bare(t.fg)}",
        f"background={bare(t.bg)}",
        f"cursor={bare(t.cursor_text)} {bare(t.cursor)}",
        f"selection-foreground={bare(t.fg)}",
        f"selection-background={bare(t.selection)}",
    ]
    lines += [f"regular{i}={bare(c)}" for i, c in enumerate(t.normal)]
    lines += [f"bright{i}={bare(c)}" for i, c in enumerate(t.bright)]
    return {f"foot/{t.name}.ini": "\n".join(lines) + "\n"}


def wezterm(t):
    quoted = (
        lambda colors: "[" + ", ".join(f'"{c}"' for c in colors) + "]"
    )  # noqa: E731
    lines = [
        f"# {HEADER.format(file=t.file)}",
        "",
        "[colors]",
        f'foreground = "{t.fg}"',
        f'background = "{t.bg}"',
        f'cursor_bg = "{t.cursor}"',
        f'cursor_fg = "{t.cursor_text}"',
        f'cursor_border = "{t.cursor}"',
        f'selection_fg = "{t.fg}"',
        f'selection_bg = "{t.selection}"',
        f"ansi = {quoted(t.normal)}",
        f"brights = {quoted(t.bright)}",
        "",
        "[metadata]",
        f'name = "{t.title}"',
        'origin_url = "https://github.com/greylocklabs/themes"',
    ]
    return {f"wezterm/{t.title}.toml": "\n".join(lines) + "\n"}


def preview(t):
    """swatch preview card"""
    w, cell, pad = 8 * 72, 72, 24

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + 2 * pad}" height="{2 * cell + 96}" '
        f'viewBox="0 0 {w + 2 * pad} {2 * cell + 96}">',
        f'<rect width="100%" height="100%" rx="16" fill="{t.bg}"/>',
        f'<text x="{pad}" y="44" font-family="Nunito, sans-serif" font-size="22" font-weight="800" '
        f'fill="{t.fg}">{t.title}</text>',
        f'<text x="{w + pad}" y="44" text-anchor="end" font-family="Nunito, sans-serif" font-size="16" '
        f'fill="{t.colors["text-muted"]}">{t.variant}</text>',
    ]

    for row, colors in enumerate((t.normal, t.bright)):
        for i, c in enumerate(colors):
            x = pad + i * cell + 4
            y = 68 + row * cell
            h = cell - 8
            w = cell - 8

            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" '
                f'height="{h}" rx="11" fill="{c}"/>'
            )

    parts.append("</svg>")
    return {f"previews/{t.name}.svg": "\n".join(parts) + "\n"}


# 'secondary' value colors the build agent's name, prompt border and spinner
OPENCODE = {
    "primary": "accent",
    "secondary": "magenta",
    "accent": "cyan",
    "error": "red",
    "warning": "yellow",
    "success": "green",
    "info": "cyan",
    "text": "fg",
    "textMuted": "muted",
    "selectedListItemText": "accent_text",
    "background": "bg",
    "backgroundPanel": "surface",
    "backgroundElement": "surface_alt",
    "backgroundMenu": "surface",
    "border": "border",
    "borderActive": "accent",
    "borderSubtle": "hairline",
    "diffAdded": "green",
    "diffRemoved": "red",
    "diffContext": "muted",
    "diffHunkHeader": "blue",
    "diffHighlightAdded": "green",
    "diffHighlightRemoved": "red",
    "diffAddedBg": "added_bg",
    "diffRemovedBg": "removed_bg",
    "diffContextBg": "surface",
    "diffLineNumber": "faint",
    "diffAddedLineNumberBg": "added_hl",
    "diffRemovedLineNumberBg": "removed_hl",
    "markdownText": "fg",
    "markdownHeading": "accent",
    "markdownLink": "blue",
    "markdownLinkText": "cyan",
    "markdownCode": "green",
    "markdownBlockQuote": "muted",
    "markdownEmph": "yellow",
    "markdownStrong": "red",
    "markdownHorizontalRule": "faint",
    "markdownListItem": "accent",
    "markdownListEnumeration": "cyan",
    "markdownImage": "blue",
    "markdownImageText": "cyan",
    "markdownCodeBlock": "fg",
    "syntaxComment": "comment",
    "syntaxKeyword": "magenta",
    "syntaxFunction": "blue",
    "syntaxVariable": "fg",
    "syntaxString": "green",
    "syntaxNumber": "yellow",
    "syntaxType": "cyan",
    "syntaxOperator": "muted",
    "syntaxPunctuation": "muted",
}


def opencode(dark, light):
    import json

    d, lt = roles(dark), roles(light)
    oc = OPENCODE.items()
    theme = {key: {"dark": d[role], "light": lt[role]} for key, role in oc}
    body = {"$schema": "https://opencode.ai/theme.json", "theme": theme}

    return {"opencode/callie.json": json.dumps(body, indent=2) + "\n"}


# formatted (fg, bg, style) in terms of roles()
NEOVIM = {
    "Normal": ("fg", "bg", ""),
    "NormalNC": ("fg", "bg", ""),
    "NormalFloat": ("fg", "surface", ""),
    "FloatBorder": ("border", "surface", ""),
    "FloatTitle": ("accent", "surface", "bold"),
    "Cursor": ("accent_text", "accent", ""),
    "CursorLine": (None, "surface", ""),
    "CursorColumn": (None, "surface", ""),
    "ColorColumn": (None, "surface", ""),
    "CursorLineNr": ("accent", None, "bold"),
    "LineNr": ("faint", None, ""),
    "SignColumn": (None, "bg", ""),
    "FoldColumn": ("faint", "bg", ""),
    "Folded": ("muted", "surface_alt", ""),
    "VertSplit": ("border", None, ""),
    "WinSeparator": ("border", None, ""),
    "Visual": (None, "selection", ""),
    "Search": ("accent_text", "yellow", ""),
    "IncSearch": ("accent_text", "accent", "bold"),
    "CurSearch": ("accent_text", "accent", "bold"),
    "MatchParen": ("accent", "surface_alt", "bold"),
    "Pmenu": ("fg", "surface", ""),
    "PmenuSel": ("accent_text", "accent", "bold"),
    "PmenuSbar": (None, "surface_alt", ""),
    "PmenuThumb": (None, "border", ""),
    "StatusLine": ("fg", "surface_alt", ""),
    "StatusLineNC": ("faint", "surface", ""),
    "TabLine": ("muted", "surface", ""),
    "TabLineSel": ("accent_text", "accent", "bold"),
    "TabLineFill": (None, "edge", ""),
    "WinBar": ("muted", None, ""),
    "NonText": ("faint", None, ""),
    "Whitespace": ("hairline", None, ""),
    "EndOfBuffer": ("bg", None, ""),
    "Directory": ("blue", None, ""),
    "Title": ("accent", None, "bold"),
    "ErrorMsg": ("red", None, "bold"),
    "WarningMsg": ("yellow", None, ""),
    "MoreMsg": ("green", None, ""),
    "Question": ("blue", None, ""),
    "ModeMsg": ("fg", None, "bold"),
    "SpecialKey": ("faint", None, ""),
    "Conceal": ("faint", None, ""),
    "QuickFixLine": (None, "surface_alt", "bold"),
    "WildMenu": ("accent_text", "accent", ""),
    "DiffAdd": (None, "added_bg", ""),
    "DiffDelete": (None, "removed_bg", ""),
    "DiffChange": (None, "changed_bg", ""),
    "DiffText": (None, "added_hl", ""),
    "Added": ("green", None, ""),
    "Removed": ("red", None, ""),
    "Changed": ("blue", None, ""),
    "SpellBad": (None, None, "undercurl"),
    "SpellCap": (None, None, "undercurl"),
    "Comment": ("comment", None, "italic"),
    "Constant": ("yellow", None, ""),
    "String": ("green", None, ""),
    "Character": ("green", None, ""),
    "Number": ("yellow", None, ""),
    "Boolean": ("yellow", None, ""),
    "Float": ("yellow", None, ""),
    "Identifier": ("fg", None, ""),
    "Function": ("blue", None, ""),
    "Statement": ("magenta", None, ""),
    "Keyword": ("magenta", None, ""),
    "Conditional": ("magenta", None, ""),
    "Repeat": ("magenta", None, ""),
    "Label": ("magenta", None, ""),
    "Exception": ("magenta", None, ""),
    "Operator": ("muted", None, ""),
    "PreProc": ("accent", None, ""),
    "Include": ("magenta", None, ""),
    "Type": ("cyan", None, ""),
    "StorageClass": ("magenta", None, ""),
    "Structure": ("cyan", None, ""),
    "Special": ("accent", None, ""),
    "Delimiter": ("muted", None, ""),
    "Tag": ("blue", None, ""),
    "Underlined": ("blue", None, "underline"),
    "Todo": ("accent_text", "yellow", "bold"),
    "Error": ("red", None, ""),
    "@variable": ("fg", None, ""),
    "@variable.builtin": ("red", None, ""),
    "@variable.parameter": ("fg", None, "italic"),
    "@variable.member": ("fg", None, ""),
    "@property": ("fg", None, ""),
    "@constant": ("yellow", None, ""),
    "@constant.builtin": ("yellow", None, ""),
    "@module": ("cyan", None, ""),
    "@string": ("green", None, ""),
    "@string.escape": ("accent", None, ""),
    "@string.special": ("accent", None, ""),
    "@function": ("blue", None, ""),
    "@function.builtin": ("blue", None, ""),
    "@function.method": ("blue", None, ""),
    "@constructor": ("cyan", None, ""),
    "@keyword": ("magenta", None, ""),
    "@keyword.function": ("magenta", None, ""),
    "@keyword.return": ("magenta", None, ""),
    "@operator": ("muted", None, ""),
    "@punctuation": ("muted", None, ""),
    "@punctuation.bracket": ("muted", None, ""),
    "@punctuation.delimiter": ("muted", None, ""),
    "@type": ("cyan", None, ""),
    "@type.builtin": ("cyan", None, ""),
    "@tag": ("magenta", None, ""),
    "@tag.attribute": ("blue", None, ""),
    "@tag.delimiter": ("muted", None, ""),
    "@comment": ("comment", None, "italic"),
    "@markup.heading": ("accent", None, "bold"),
    "@markup.strong": (None, None, "bold"),
    "@markup.italic": (None, None, "italic"),
    "@markup.link": ("blue", None, "underline"),
    "@markup.link.label": ("cyan", None, ""),
    "@markup.raw": ("green", None, ""),
    "@markup.quote": ("muted", None, "italic"),
    "@markup.list": ("accent", None, ""),
    "@diff.plus": ("green", None, ""),
    "@diff.minus": ("red", None, ""),
    "@diff.delta": ("blue", None, ""),
    "DiagnosticError": ("red", None, ""),
    "DiagnosticWarn": ("yellow", None, ""),
    "DiagnosticInfo": ("cyan", None, ""),
    "DiagnosticHint": ("blue", None, ""),
    "DiagnosticOk": ("green", None, ""),
    "DiagnosticUnderlineError": (None, None, "undercurl"),
    "DiagnosticUnderlineWarn": (None, None, "undercurl"),
    "DiagnosticUnderlineInfo": (None, None, "undercurl"),
    "DiagnosticUnderlineHint": (None, None, "undercurl"),
    "LspReferenceText": (None, "surface_alt", ""),
    "LspReferenceRead": (None, "surface_alt", ""),
    "LspReferenceWrite": (None, "surface_alt", ""),
    "LspInlayHint": ("faint", None, "italic"),
    "GitSignsAdd": ("green", None, ""),
    "GitSignsChange": ("blue", None, ""),
    "GitSignsDelete": ("red", None, ""),
    "TelescopeNormal": ("fg", "surface", ""),
    "TelescopeBorder": ("border", "surface", ""),
    "TelescopeTitle": ("accent", None, "bold"),
    "TelescopeSelection": (None, "surface_alt", ""),
    "TelescopeMatching": ("accent", None, "bold"),
    "TelescopePromptPrefix": ("accent", None, ""),
    "BufferLineFill": (None, "edge", ""),
    "BufferLineBufferSelected": ("fg", None, "bold"),
    "BufferLineIndicatorSelected": ("accent", None, ""),
    "WhichKey": ("accent", None, ""),
    "WhichKeyGroup": ("blue", None, ""),
    "WhichKeyDesc": ("fg", None, ""),
    "IblIndent": ("hairline", None, ""),
    "IblScope": ("border", None, ""),
    "NeoTreeNormal": ("fg", "bg", ""),
    "NeoTreeDirectoryName": ("blue", None, ""),
    "NeoTreeGitModified": ("yellow", None, ""),
    "NvimTreeFolderName": ("blue", None, ""),
    "MiniStatuslineModeNormal": ("accent_text", "accent", "bold"),
    "BlinkCmpMenu": ("fg", "surface", ""),
    "BlinkCmpMenuBorder": ("border", "surface", ""),
    "BlinkCmpMenuSelection": ("accent_text", "accent", ""),
    "CmpItemAbbrMatch": ("accent", None, "bold"),
    "CmpItemKind": ("cyan", None, ""),
}
UNDERCURL = {
    "SpellBad": "red",
    "SpellCap": "yellow",
    "DiagnosticUnderlineError": "red",
    "DiagnosticUnderlineWarn": "yellow",
    "DiagnosticUnderlineInfo": "cyan",
    "DiagnosticUnderlineHint": "blue",
}


def neovim(dark, light):
    def palette(t):
        r = roles(t)
        lines = []

        for group, (fg, bg, style) in NEOVIM.items():
            spec = []
            if fg:
                spec.append(f'fg = "{r[fg]}"')
            if bg:
                spec.append(f'bg = "{r[bg]}"')
            if group in UNDERCURL:
                spec.append(f'sp = "{r[UNDERCURL[group]]}"')
            spec += [f"{s} = true" for s in style.split()]
            lines.append(f'    ["{group}"] = {{ {", ".join(spec)} }},')

        ansi = ", ".join(f'"{c}"' for c in t.normal + t.bright)

        return "\n".join(lines), ansi

    dark_groups, dark_ansi = palette(dark)
    light_groups, light_ansi = palette(light)
    header = f"-- {HEADER.format(file='callie.toml and callie-light.toml')}"
    text = f"""{header}
-- callie colors for neovim: dark or light, following 'background'
local themes = {{
  dark = {{
    ansi = {{ {dark_ansi} }},
    groups = {{
{dark_groups}
    }},
  }},
  light = {{
    ansi = {{ {light_ansi} }},
    groups = {{
{light_groups}
    }},
  }},
}}

vim.cmd("highlight clear")
if vim.fn.exists("syntax_on") == 1 then
  vim.cmd("syntax reset")
end
vim.o.termguicolors = true
local theme = themes[vim.o.background] or themes.dark
vim.g.colors_name = vim.o.background == "light" and "callie-light" or "callie"
for group, spec in pairs(theme.groups) do
  vim.api.nvim_set_hl(0, group, spec)
end
for i, color in ipairs(theme.ansi) do
  vim.g["terminal_color_" .. (i - 1)] = color
end
"""
    light_file = f"""{header}
vim.o.background = "light"
vim.cmd("runtime colors/callie.lua")
"""
    return {"../colors/callie.lua": text, "../colors/callie-light.lua": light_file}


# same deal as neovim
EMACS = {
    "default": ("fg", "bg", ""),
    "cursor": (None, "accent", ""),
    "region": (None, "selection", "extend"),
    "secondary-selection": (None, "surface_alt", "extend"),
    "highlight": (None, "surface_alt", ""),
    "hl-line": (None, "surface", "extend"),
    "fringe": ("faint", "bg", ""),
    "line-number": ("faint", "bg", ""),
    "line-number-current-line": ("accent", "bg", "bold"),
    "vertical-border": ("border", None, ""),
    "window-divider": ("border", None, ""),
    "window-divider-first-pixel": ("border", None, ""),
    "window-divider-last-pixel": ("border", None, ""),
    "fill-column-indicator": ("hairline", None, ""),
    "shadow": ("faint", None, ""),
    "mode-line": ("fg", "surface_alt", ""),
    "mode-line-inactive": ("faint", "surface", ""),
    "mode-line-highlight": ("accent", None, ""),
    "mode-line-emphasis": ("accent", None, "bold"),
    "mode-line-buffer-id": ("fg", None, "bold"),
    "header-line": ("muted", "surface", ""),
    "minibuffer-prompt": ("accent", None, "bold"),
    "tooltip": ("fg", "surface", ""),
    "link": ("blue", None, "underline"),
    "link-visited": ("magenta", None, "underline"),
    "error": ("red", None, "bold"),
    "warning": ("yellow", None, ""),
    "success": ("green", None, ""),
    "escape-glyph": ("accent", None, ""),
    "homoglyph": ("accent", None, ""),
    "help-key-binding": ("accent", "surface_alt", ""),
    "match": ("accent_text", "yellow", ""),
    "isearch": ("accent_text", "accent", "bold"),
    "lazy-highlight": ("accent_text", "yellow", ""),
    "isearch-fail": ("accent_text", "red", ""),
    "show-paren-match": ("accent", "surface_alt", "bold"),
    "show-paren-mismatch": ("accent_text", "red", "bold"),
    "trailing-whitespace": (None, "removed_bg", ""),
    "whitespace-trailing": ("faint", "removed_bg", ""),
    "whitespace-line": ("yellow", None, ""),
    "whitespace-tab": ("hairline", None, ""),
    "whitespace-space": ("hairline", None, ""),
    "whitespace-newline": ("hairline", None, ""),
    "whitespace-empty": (None, "surface", ""),
    "whitespace-indentation": ("hairline", None, ""),
    "whitespace-space-after-tab": ("hairline", None, ""),
    "tab-bar": ("muted", "edge", ""),
    "tab-bar-tab": ("accent_text", "accent", "bold"),
    "tab-bar-tab-inactive": ("muted", "surface", ""),
    "tab-line": ("muted", "edge", ""),
    "completions-common-part": ("accent", None, "bold"),
    "completions-first-difference": ("fg", None, "bold"),
    "completions-annotations": ("faint", None, "italic"),
    "font-lock-comment-face": ("comment", None, "italic"),
    "font-lock-comment-delimiter-face": ("comment", None, "italic"),
    "font-lock-doc-face": ("muted", None, "italic"),
    "font-lock-doc-markup-face": ("accent", None, ""),
    "font-lock-string-face": ("green", None, ""),
    "font-lock-keyword-face": ("magenta", None, ""),
    "font-lock-builtin-face": ("blue", None, ""),
    "font-lock-function-name-face": ("blue", None, ""),
    "font-lock-function-call-face": ("blue", None, ""),
    "font-lock-variable-name-face": ("fg", None, ""),
    "font-lock-variable-use-face": ("fg", None, ""),
    "font-lock-property-name-face": ("fg", None, ""),
    "font-lock-property-use-face": ("fg", None, ""),
    "font-lock-constant-face": ("yellow", None, ""),
    "font-lock-number-face": ("yellow", None, ""),
    "font-lock-type-face": ("cyan", None, ""),
    "font-lock-preprocessor-face": ("accent", None, ""),
    "font-lock-warning-face": ("yellow", None, "bold"),
    "font-lock-negation-char-face": ("red", None, ""),
    "font-lock-escape-face": ("accent", None, ""),
    "font-lock-regexp-grouping-backslash": ("accent", None, ""),
    "font-lock-regexp-grouping-construct": ("accent", None, ""),
    "font-lock-operator-face": ("muted", None, ""),
    "font-lock-punctuation-face": ("muted", None, ""),
    "font-lock-bracket-face": ("muted", None, ""),
    "font-lock-delimiter-face": ("muted", None, ""),
    "font-lock-misc-punctuation-face": ("muted", None, ""),
    "flymake-error": (None, None, ""),
    "flymake-warning": (None, None, ""),
    "flymake-note": (None, None, ""),
    "flycheck-error": (None, None, ""),
    "flycheck-warning": (None, None, ""),
    "flycheck-info": (None, None, ""),
    "flyspell-incorrect": (None, None, ""),
    "flyspell-duplicate": (None, None, ""),
    "compilation-error": ("red", None, ""),
    "compilation-warning": ("yellow", None, ""),
    "compilation-info": ("cyan", None, ""),
    "compilation-line-number": ("faint", None, ""),
    "eldoc-highlight-function-argument": ("accent", None, "bold"),
    "lsp-face-highlight-textual": (None, "surface_alt", ""),
    "lsp-face-highlight-read": (None, "surface_alt", ""),
    "lsp-face-highlight-write": (None, "surface_alt", "bold"),
    "lsp-inlay-hint-face": ("faint", None, "italic"),
    "lsp-ui-doc-background": (None, "surface", ""),
    "lsp-ui-peek-peek": (None, "surface", ""),
    "lsp-ui-peek-list": (None, "surface", ""),
    "lsp-ui-peek-selection": ("accent_text", "accent", "bold"),
    "lsp-ui-peek-highlight": ("accent", None, "bold"),
    "lsp-ui-peek-header": ("fg", "surface_alt", "bold"),
    "diff-added": (None, "added_bg", "extend"),
    "diff-removed": (None, "removed_bg", "extend"),
    "diff-changed": (None, "changed_bg", "extend"),
    "diff-refine-added": (None, "added_hl", ""),
    "diff-refine-removed": (None, "removed_hl", ""),
    "diff-refine-changed": (None, "added_hl", ""),
    "diff-header": ("muted", "surface", ""),
    "diff-file-header": ("accent", "surface", "bold"),
    "diff-hunk-header": ("blue", "surface", ""),
    "diff-indicator-added": ("green", None, ""),
    "diff-indicator-removed": ("red", None, ""),
    "diff-hl-insert": ("green", "green", ""),
    "diff-hl-delete": ("red", "red", ""),
    "diff-hl-change": ("blue", "blue", ""),
    "magit-section-heading": ("accent", None, "bold"),
    "magit-section-highlight": (None, "surface", "extend"),
    "magit-branch-local": ("blue", None, ""),
    "magit-branch-remote": ("green", None, ""),
    "magit-branch-current": ("blue", None, "bold"),
    "magit-tag": ("yellow", None, ""),
    "magit-hash": ("faint", None, ""),
    "magit-dimmed": ("faint", None, ""),
    "magit-log-author": ("cyan", None, ""),
    "magit-log-date": ("faint", None, ""),
    "magit-diff-file-heading": ("fg", None, "bold"),
    "magit-diff-context": ("faint", None, "extend"),
    "magit-diff-context-highlight": ("muted", "surface", "extend"),
    "magit-diff-hunk-heading": ("muted", "surface_alt", "extend"),
    "magit-diff-hunk-heading-highlight": ("fg", "border", "extend"),
    "magit-diff-added": ("green", "added_bg", "extend"),
    "magit-diff-removed": ("red", "removed_bg", "extend"),
    "magit-diff-added-highlight": ("green", "added_hl", "extend"),
    "magit-diff-removed-highlight": ("red", "removed_hl", "extend"),
    "vertico-current": (None, "surface_alt", "extend"),
    "orderless-match-face-0": ("accent", None, "bold"),
    "orderless-match-face-1": ("blue", None, "bold"),
    "orderless-match-face-2": ("cyan", None, "bold"),
    "orderless-match-face-3": ("yellow", None, "bold"),
    "corfu-default": ("fg", "surface", ""),
    "corfu-current": ("accent_text", "accent", "bold"),
    "corfu-border": (None, "border", ""),
    "corfu-bar": (None, "border", ""),
    "which-key-key-face": ("accent", None, ""),
    "which-key-group-description-face": ("blue", None, ""),
    "which-key-command-description-face": ("fg", None, ""),
    "which-key-separator-face": ("faint", None, ""),
    "centaur-tabs-default": (None, "edge", ""),
    "centaur-tabs-selected": ("fg", "bg", "bold"),
    "centaur-tabs-unselected": ("muted", "surface", ""),
    "centaur-tabs-selected-modified": ("fg", "bg", "bold"),
    "centaur-tabs-unselected-modified": ("muted", "surface", ""),
    "centaur-tabs-active-bar-face": (None, "accent", ""),
    "centaur-tabs-modified-marker-selected": ("accent", "bg", ""),
    "centaur-tabs-modified-marker-unselected": ("accent", "surface", ""),
    "doom-modeline-bar": (None, "accent", ""),
    "doom-modeline-bar-inactive": (None, "surface", ""),
    "doom-modeline-buffer-modified": ("accent", None, "bold"),
    "doom-modeline-project-dir": ("blue", None, "bold"),
    "doom-modeline-info": ("green", None, ""),
    "doom-modeline-warning": ("yellow", None, ""),
    "doom-modeline-urgent": ("red", None, "bold"),
    "doom-modeline-evil-normal-state": ("accent", None, ""),
    "doom-modeline-evil-insert-state": ("green", None, ""),
    "doom-modeline-evil-visual-state": ("yellow", None, ""),
    "doom-modeline-evil-replace-state": ("red", None, ""),
    "doom-modeline-evil-emacs-state": ("magenta", None, ""),
    "dashboard-banner-logo-title": ("accent", None, "bold"),
    "dashboard-heading": ("blue", None, "bold"),
    "dashboard-items-face": ("fg", None, ""),
    "dired-directory": ("blue", None, ""),
    "dired-symlink": ("cyan", None, ""),
    "dired-header": ("accent", None, "bold"),
    "dired-flagged": ("red", None, ""),
    "dired-marked": ("yellow", None, "bold"),
    "treemacs-root-face": ("accent", None, "bold"),
    "treemacs-directory-face": ("blue", None, ""),
    "treemacs-file-face": ("fg", None, ""),
    "treemacs-git-modified-face": ("yellow", None, ""),
    "treemacs-git-added-face": ("green", None, ""),
    "treemacs-git-untracked-face": ("faint", None, ""),
    "org-document-title": ("accent", None, "bold"),
    "org-document-info": ("muted", None, ""),
    "org-level-1": ("accent", None, "bold"),
    "org-level-2": ("blue", None, "bold"),
    "org-level-3": ("cyan", None, "bold"),
    "org-level-4": ("magenta", None, "bold"),
    "org-level-5": ("yellow", None, ""),
    "org-level-6": ("green", None, ""),
    "org-level-7": ("accent", None, ""),
    "org-level-8": ("blue", None, ""),
    "org-block": (None, "surface", "extend"),
    "org-block-begin-line": ("faint", "surface", "italic extend"),
    "org-block-end-line": ("faint", "surface", "italic extend"),
    "org-code": ("green", None, ""),
    "org-verbatim": ("green", None, ""),
    "org-quote": ("muted", None, "italic"),
    "org-todo": ("yellow", None, "bold"),
    "org-done": ("faint", None, "bold"),
    "org-headline-done": ("faint", None, ""),
    "org-link": ("blue", None, "underline"),
    "org-date": ("cyan", None, ""),
    "org-tag": ("faint", None, ""),
    "org-meta-line": ("faint", None, ""),
    "org-table": ("muted", None, ""),
    "markdown-header-face": ("accent", None, "bold"),
    "markdown-code-face": ("green", "surface", "extend"),
    "markdown-inline-code-face": ("green", None, ""),
    "markdown-link-face": ("cyan", None, ""),
    "markdown-url-face": ("blue", None, "underline"),
    "markdown-blockquote-face": ("muted", None, "italic"),
    "markdown-list-face": ("accent", None, ""),
    "markdown-markup-face": ("faint", None, ""),
}
EMACS_WAVE = {
    "flymake-error": "red",
    "flymake-warning": "yellow",
    "flymake-note": "cyan",
    "flycheck-error": "red",
    "flycheck-warning": "yellow",
    "flycheck-info": "cyan",
    "flyspell-incorrect": "red",
    "flyspell-duplicate": "yellow",
}
EMACS_STYLE = {
    "bold": ":weight bold",
    "italic": ":slant italic",
    "underline": ":underline t",
    "extend": ":extend t",
}
EMACS_DOC = {
    "dark": "callie's main pink accent on a warm purple background",
    "light": "callie's pinks on a light background",
}


def emacs(t):
    """one deftheme per variant"""
    r = roles(t)
    faces = []

    for face, (fg, bg, style) in EMACS.items():
        spec = []
        if fg:
            spec.append(f':foreground "{r[fg]}"')
        if bg:
            spec.append(f':background "{r[bg]}"')
        if face in EMACS_WAVE:
            spec.append(f':underline (:style wave :color "{r[EMACS_WAVE[face]]}")')

        spec += [EMACS_STYLE[s] for s in style.split()]
        faces.append(f" '({face} ((t ({' '.join(spec)}))))")

    names = [f"ansi-color-{c}" for c in ANSI] + [f"ansi-color-bright-{c}" for c in ANSI]
    faces += [
        f' \'({n} ((t (:foreground "{c}" :background "{c}"))))'
        for n, c in zip(names, t.normal + t.bright)
    ]

    faces_text = "\n".join(faces)
    file = f"{t.name}-theme.el"
    text = f""";;; {file} --- {t.title} theme -*- lexical-binding: t; -*-

;; {HEADER.format(file=t.file)}

;; URL: https://github.com/greylocklabs/themes
;; Package-Requires: ((emacs "29.1"))

;;; Commentary:

;; {t.title} for emacs
;; use `theme-choose-variant' to switch between callie and callie-light

;;; Code:

(deftheme {t.name}
  "{EMACS_DOC[t.variant]}"
  :background-mode '{t.variant}
  :kind 'color-scheme
  :family 'callie)

(custom-theme-set-faces
 '{t.name}
{faces_text})

;;;###autoload
(when load-file-name
  (add-to-list 'custom-theme-load-path
               (file-name-as-directory (file-name-directory load-file-name))))

(provide-theme '{t.name})

;;; {file} ends here
"""
    return {f"emacs/{file}": text}


def css(dark, light):
    """css variables (light by default and dark when the system or data-theme attribute says so)"""

    def block(t, indent):
        pad = " " * indent
        return "\n".join(
            f"{pad}--callie-{k.replace('_', '-')}: {v};" for k, v in roles(t).items()
        )

    text = f"""/* {HEADER.format(file='callie.toml and callie-light.toml')} */
:root {{
{block(light, 2)}
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
{block(dark, 4)}
  }}
}}
:root[data-theme="dark"] {{
{block(dark, 2)}
}}
"""
    return {"css/callie.css": text}


def palette_json(dark, light):
    import json

    body = {"generated": HEADER.format(file="callie.toml and callie-light.toml")}
    for t in (dark, light):
        body[t.name] = {
            "name": t.title,
            "variant": t.variant,
            "colors": t.colors,
            "terminal": t.terminal,
            "roles": roles(t),
            "slack": slack_colors(t),
        }

    return {"json/callie.json": json.dumps(body, indent=2) + "\n"}


def tuicr(t):
    """tuicr multiplexer / tmux alternative"""
    r = roles(t)
    keys = {
        "panel_bg": "bg",
        "bg_highlight": "surface_alt",
        "fg_primary": "fg",
        "fg_secondary": "muted",
        "fg_dim": "faint",
        "diff_add": "green",
        "diff_add_bg": "added_bg",
        "diff_del": "red",
        "diff_del_bg": "removed_bg",
        "diff_context": "fg",
        "diff_hunk_header": "blue",
        "expanded_context_fg": "faint",
        "syntax_add_bg": "added_bg",
        "syntax_del_bg": "removed_bg",
        "file_added": "green",
        "file_modified": "yellow",
        "file_deleted": "red",
        "file_renamed": "magenta",
        "reviewed": "green",
        "pending": "yellow",
        "comment_note": "blue",
        "comment_suggestion": "cyan",
        "comment_issue": "red",
        "comment_praise": "green",
        "border_focused": "accent",
        "border_unfocused": "border",
        "status_bar_bg": "surface",
        "cursor_color": "accent",
        "cursor_line_bg": "surface",
        "branch_name": "magenta",
        "help_indicator": "faint",
        "message_info_fg": "bg",
        "message_info_bg": "blue",
        "message_warning_fg": "bg",
        "message_warning_bg": "yellow",
        "message_error_fg": "bg",
        "message_error_bg": "red",
        "update_badge_fg": "accent_text",
        "update_badge_bg": "accent",
        "mode_fg": "accent_text",
        "mode_bg": "accent",
    }

    lines = [f"# {t.title}: {HEADER.format(file=t.file)}"]
    lines += [f'{k} = "{r[v]}"' for k, v in keys.items()]

    return {f"tuicr/{t.name}.toml": "\n".join(lines) + "\n"}


def herdr(t):
    """[theme] section for herdr's config.toml"""
    r = roles(t)
    r["overlay0"] = mix(t.bg, r["comment"], 0.5)
    r["overlay1"] = mix(t.bg, r["comment"], 0.75)

    keys = {
        "accent": "accent",
        "text": "fg",
        "subtext0": "muted",
        "panel_bg": None,
        "sidebar_bg": "bg",
        "active_row_bg": "surface_alt",
        "selection_bg": "selection",
        "surface0": "surface_alt",
        "surface1": "border",
        "surface_dim": "surface",
        "overlay0": "overlay0",
        "overlay1": "overlay1",
        "mauve": "magenta",
        "green": "green",
        "yellow": "yellow",
        "red": "red",
        "blue": "blue",
        "teal": "cyan",
        "peach": "yellow",
    }
    lines = [
        f"# {t.title}: {HEADER.format(file=t.file)}",
        "# replace the [theme] section of ~/.config/herdr/config.toml with this",
        "[theme]",
        'name = "terminal"',
        "",
        "[theme.custom]",
    ]

    for key, role in keys.items():
        lines.append(f'{key} = "reset"' if role is None else f'{key} = "{r[role]}"')

    return {f"herdr/{t.name}.toml": "\n".join(lines) + "\n"}


def claude_code(t):
    """claude code custom theme"""
    import json

    r = roles(t)
    term = t.terminal
    # pastel stand-ins for the subagent colors Callie has no ansi slot for
    purple, orange = (
        ("#c6b3ef", "#ebb898") if t.variant == "dark" else ("#6f58a6", "#9a5c2e")
    )
    overrides = {
        "claude": r["accent"],
        "claudeShimmer": term["bright-magenta"],
        "text": r["fg"],
        "inverseText": r["bg"],
        "inactive": r["comment"],
        "inactiveShimmer": r["muted"],
        "subtle": r["border"],
        "suggestion": r["magenta"],
        # draws dialog borders, and code in claude's replies
        "permission": r["yellow"],
        "permissionShimmer": term["bright-yellow"],
        "remember": r["cyan"],
        "success": r["green"],
        "error": r["red"],
        "warning": r["yellow"],
        "warningShimmer": term["bright-yellow"],
        "merged": r["magenta"],
        "promptBorder": r["comment"],
        "promptBorderShimmer": r["muted"],
        "planMode": r["cyan"],
        "autoAccept": r["magenta"],
        "bashBorder": r["accent"],
        "ide": r["blue"],
        "fastMode": r["yellow"],
        "fastModeShimmer": term["bright-yellow"],
        "diffAdded": r["added_bg"],
        "diffRemoved": r["removed_bg"],
        "diffAddedDimmed": mix(t.bg, term["green"], 0.08),
        "diffRemovedDimmed": mix(t.bg, term["red"], 0.08),
        "diffAddedWord": r["added_hl"],
        "diffRemovedWord": r["removed_hl"],
        "userMessageBackground": r["surface"],
        "userMessageBackgroundHover": r["surface_alt"],
        "bashMessageBackgroundColor": r["surface"],
        "memoryBackgroundColor": r["surface"],
        "selectionBg": r["selection"],
        "composerSidebarBackground": r["surface"],
        "rate_limit_fill": r["accent"],
        "rate_limit_empty": r["border"],
        "briefLabelYou": r["accent"],
        "briefLabelClaude": r["magenta"],
        "red_FOR_SUBAGENTS_ONLY": r["red"],
        "blue_FOR_SUBAGENTS_ONLY": r["blue"],
        "green_FOR_SUBAGENTS_ONLY": r["green"],
        "yellow_FOR_SUBAGENTS_ONLY": r["yellow"],
        "purple_FOR_SUBAGENTS_ONLY": purple,
        "orange_FOR_SUBAGENTS_ONLY": orange,
        "pink_FOR_SUBAGENTS_ONLY": r["accent"],
        "cyan_FOR_SUBAGENTS_ONLY": r["cyan"],
        # tokens the docs leave out (as of december 2026)
        "background": r["magenta"],
        "claudeBlue_FOR_SYSTEM_SPINNER": r["accent"],
        "claudeBlueShimmer_FOR_SYSTEM_SPINNER": term["bright-magenta"],
        "professionalBlue": r["magenta"],
        "chromeYellow": r["yellow"],
        "effortUltra": r["accent"],
        "clawd_body": r["accent"],
        "clawd_background": r["bg"],
        "rainbow_red": r["red"],
        "rainbow_orange": orange,
        "rainbow_yellow": r["yellow"],
        "rainbow_green": r["green"],
        "rainbow_blue": r["blue"],
        "rainbow_indigo": purple,
        "rainbow_violet": r["magenta"],
        "rainbow_red_shimmer": term["bright-red"],
        "rainbow_orange_shimmer": mix(orange, "#ffffff", 0.25),
        "rainbow_yellow_shimmer": term["bright-yellow"],
        "rainbow_green_shimmer": term["bright-green"],
        "rainbow_blue_shimmer": term["bright-blue"],
        "rainbow_indigo_shimmer": mix(purple, "#ffffff", 0.25),
        "rainbow_violet_shimmer": term["bright-magenta"],
    }
    body = {"name": t.title, "base": t.variant, "overrides": overrides}
    return {f"claude-code/{t.name}.json": json.dumps(body, indent=2) + "\n"}


def slack_colors(t):
    """slack's sidebar theme"""
    r = roles(t)
    order = [
        "bg",
        "surface_alt",
        "accent",
        "accent_text",
        "surface_alt",
        "fg",
        "green",
        "red",
        "edge",
        "fg",
    ]

    return ",".join(r[k] for k in order)


def slack(t):
    return {f"slack/{t.name}.txt": slack_colors(t) + "\n"}


def discord(t):
    """a flavor of refact0r's midnight theme for vencord or betterdiscord"""
    r, term = roles(t), t.terminal

    def scale(color, toward):
        return [mix(color, toward, a) for a in (0.0, 0.12, 0.24, 0.36, 0.48)]

    lines = [
        "/**",
        f" * @name {t.title}",
        f" * @description {t.title}, from greylocklabs/themes",
        " * @author Greylock Labs",
        " * @website https://greylocklabs.org/brand",
        " * @source https://github.com/greylocklabs/themes",
        "*/",
        f"/* {HEADER.format(file=t.file)} */",
        "@import url('https://refact0r.github.io/midnight-discord/build/midnight.css');",
        "",
        ":root {",
        "    --colors: on;",
        f"    --text-0: {r['accent_text']};",
        f"    --text-1: {t.colors['text']};",
        f"    --text-2: {r['fg']};",
        f"    --text-3: {r['muted']};",
        f"    --text-4: {r['faint']};",
        f"    --text-5: {mix(r['bg'], r['faint'], 0.5)};",
        f"    --bg-1: {r['border']};",
        f"    --bg-2: {r['surface_alt']};",
        f"    --bg-3: {r['surface']};",
        f"    --bg-4: {r['bg']};",
        f"    --hover: color-mix(in srgb, {r['muted']} 8%, transparent);",
        f"    --active: color-mix(in srgb, {r['muted']} 16%, transparent);",
        f"    --active-2: color-mix(in srgb, {r['muted']} 24%, transparent);",
        "    --message-hover: color-mix(in srgb, black 10%, transparent);",
    ]

    for i, c in enumerate(scale(r["accent"], r["bg"]), 1):
        lines.append(f"    --accent-{i}: {c};")

    lines.append("    --accent-new: var(--accent-2);")

    hues = {
        "red": "red",
        "green": "green",
        "blue": "blue",
        "yellow": "yellow",
        "purple": "magenta",
    }

    for name, role in hues.items():
        for i, c in enumerate(
            scale(term[f"bright-{role}"] if t.variant == "dark" else r[role], r["bg"]),
            1,
        ):
            lines.append(f"    --{name}-{i}: {c};")
    lines.append("}")

    return {f"discord/{t.name}.theme.css": "\n".join(lines) + "\n"}


def lazygit(t):
    """gui.theme section of lazygit's config"""
    r = roles(t)
    theme = {
        "activeBorderColor": [r["accent"], "bold"],
        "inactiveBorderColor": [r["border"]],
        "searchingActiveBorderColor": [r["yellow"], "bold"],
        "optionsTextColor": [r["blue"]],
        "selectedLineBgColor": [r["surface_alt"]],
        "inactiveViewSelectedLineBgColor": [r["surface"]],
        "cherryPickedCommitFgColor": [r["accent_text"]],
        "cherryPickedCommitBgColor": [r["cyan"]],
        "markedBaseCommitFgColor": [r["accent_text"]],
        "markedBaseCommitBgColor": [r["yellow"]],
        "unstagedChangesColor": [r["red"]],
        "defaultFgColor": [r["fg"]],
    }

    lines = [f"# {t.title}: {HEADER.format(file=t.file)}", "gui:", "  theme:"]

    for key, value in theme.items():
        lines.append(f"    {key}:")
        lines += [f'      - "{v}"' for v in value]

    return {f"lazygit/{t.name}.yml": "\n".join(lines) + "\n"}


def gh_dash(t):
    """colors for gh-dash (all must be set)"""
    r = roles(t)
    colors = {
        "text": {
            "primary": r["fg"],
            "secondary": r["muted"],
            "inverted": r["accent_text"],
            "faint": r["faint"],
            "warning": r["yellow"],
            "success": r["green"],
            "error": r["red"],
            "actor": r["magenta"],
        },
        "background": {"selected": r["surface_alt"]},
        "border": {
            "primary": r["accent"],
            "secondary": r["border"],
            "faint": r["hairline"],
        },
        "icon": {
            "newcontributor": r["cyan"],
            "contributor": r["blue"],
            "collaborator": r["magenta"],
            "member": r["magenta"],
            "owner": r["accent"],
            "unknownrole": r["faint"],
        },
    }

    lines = [f"# {t.title}: {HEADER.format(file=t.file)}", "theme:", "  colors:"]

    for group, values in colors.items():
        lines.append(f"    {group}:")
        lines += [f'      {k}: "{v}"' for k, v in values.items()]

    return {f"gh-dash/{t.name}.yml": "\n".join(lines) + "\n"}


YOUTUBE = {
    "--yt-spec-base-background": "bg",
    "--yt-spec-raised-background": "surface",
    "--yt-spec-menu-background": "surface",
    "--yt-spec-inverted-background": "fg",
    "--yt-spec-additive-background": "surface_alt",
    "--yt-spec-general-background-a": "bg",
    "--yt-spec-general-background-b": "surface",
    "--yt-spec-general-background-c": "surface_alt",
    "--yt-spec-brand-background-solid": "bg",
    "--yt-spec-brand-background-primary": "bg",
    "--yt-spec-brand-background-secondary": "surface",
    "--yt-spec-snackbar-background": "surface_alt",
    "--yt-spec-badge-chip-background": "surface_alt",
    "--yt-spec-button-chip-background-hover": "border",
    "--yt-spec-10-percent-layer": "border",
    "--yt-spec-outline": "border",
    "--yt-spec-text-primary": "fg",
    "--yt-spec-text-primary-inverse": "bg",
    "--yt-spec-text-secondary": "muted",
    "--yt-spec-text-disabled": "faint",
    "--yt-spec-icon-active-other": "muted",
    "--yt-spec-icon-inactive": "faint",
    "--yt-spec-icon-disabled": "faint",
    "--yt-spec-call-to-action": "accent",
    "--yt-spec-call-to-action-inverse": "accent",
    "--yt-spec-brand-link-text": "accent",
    "--yt-spec-themed-blue": "accent",
    "--yt-spec-suggested-action": "surface_alt",
    "--yt-spec-static-brand-red": "accent",
    "--yt-spec-red-indicator": "accent",
    "--yt-spec-error-indicator": "red",
    "--yt-spec-themed-green": "green",
}


def youtube(dark, light):
    """css to be pasted in youtube enhancer's custom css box"""

    # youtube sets its colors on html[dark] and on inner [dark] elements
    def block(t, selector, scope):
        r = roles(t)
        out = (
            [f"{selector} {{"] + [f"  {k}: {r[v]};" for k, v in YOUTUBE.items()] + ["}"]
        )
        out += [
            f"{scope} .ytp-play-progress, {scope} .ytp-swatch-background-color {{",
            f"  background: {r['accent']} !important;",
            "}",
            f"{scope} .ytp-load-progress {{ background: {r['border']} !important; }}",
            f"{scope} ::selection {{ background: {r['selection']}; color: {r['fg']}; }}",
        ]
        return "\n".join(out)

    text = (
        f"/* {HEADER.format(file='callie.toml and callie-light.toml')} */\n"
        "/* Callie in YouTube's dark appearance, Callie Light in its light one. */\n"
        + block(dark, "html[dark], html[dark] [dark]", "html[dark]")
        + "\n"
        + block(light, "html:not([dark])", "html:not([dark])")
        + "\n"
    )

    r = roles(dark)
    enhancer = (
        f"/* {HEADER.format(file='callie.toml')} */\n"
        "/* Callie for Enhancer for YouTube's custom theme box; always dark. */\n"
        + block(dark, "html:root, [dark]", "html")
        + "\n"
        + f"html {{\n  --efyt-accent-color: {r['accent']};\n  --main-color: {r['accent']};\n}}\n"
        + "* {\n"
        + f"  scrollbar-color: {mix(r['bg'], r['comment'], 0.5)} transparent !important;\n"
        + "  scrollbar-width: thin !important;\n}\n"
    )

    return {"youtube/callie.css": text, "youtube/enhancer-for-youtube.css": enhancer}


def gogh(t):
    """gogh and iterm2-color-schemes provide colors for most terminal apps"""
    lines = [
        f"# {HEADER.format(file=t.file)}",
        f'name: "{t.title}"',
        'author: "Greylock Labs (https://github.com/greylocklabs/themes)"',
        f'variant: "{t.variant}"',
        "",
    ]
    lines += [f'color_{i:02d}: "{c}"' for i, c in enumerate(t.normal, 1)] + [""]
    lines += [f'color_{i:02d}: "{c}"' for i, c in enumerate(t.bright, 9)] + [""]
    lines += [
        f'background: "{t.bg}"',
        f'foreground: "{t.fg}"',
        f'cursor: "{t.cursor}"',
        f'cursor_text: "{t.cursor_text}"',
        f'selection: "{t.selection}"',
        f'selection_text: "{t.fg}"',
    ]

    return {f"gogh/{t.title}.yml": "\n".join(lines) + "\n"}


def gh_enhance(t):
    """bubbletint theme file for gh-enhance's ENHANCE_THEME"""
    import json

    r, term = roles(t), t.terminal
    body = {
        "display_name": t.title,
        "id": t.name,
        "dark": t.variant == "dark",
        "fg": r["fg"],
        "bg": r["bg"],
        "selection_bg": r["selection"],
        "cursor": r["accent"],
        "black": term["black"],
        "red": r["red"],
        "green": r["green"],
        "yellow": r["yellow"],
        "blue": r["magenta"],
        "purple": r["magenta"],
        "cyan": r["cyan"],
        "white": term["white"],
        "bright_black": term["bright-black"],
        "bright_red": term["bright-red"],
        "bright_green": r["green"],
        "bright_yellow": term["bright-yellow"],
        "bright_blue": r["accent"],
        "bright_purple": term["bright-magenta"],
        "bright_cyan": term["bright-cyan"],
        "bright_white": term["bright-white"],
    }

    return {f"gh-enhance/{t.name}.json": json.dumps(body, indent=2) + "\n"}


TMTHEME_SCOPES = [
    ("Comment", "comment, punctuation.definition.comment", "comment", "italic"),
    ("String", "string, punctuation.definition.string", "green", ""),
    ("Escape", "constant.character.escape, string.regexp", "accent", ""),
    (
        "Constant",
        "constant, constant.numeric, constant.language, support.constant",
        "yellow",
        "",
    ),
    (
        "Keyword",
        "keyword, keyword.control, storage, storage.type, storage.modifier",
        "magenta",
        "",
    ),
    ("Operator", "keyword.operator, punctuation", "muted", ""),
    (
        "Function",
        "entity.name.function, support.function, meta.function-call",
        "blue",
        "",
    ),
    (
        "Type",
        "entity.name.type, entity.name.class, support.type, support.class",
        "cyan",
        "",
    ),
    ("Parameter", "variable.parameter", "fg", "italic"),
    ("Built-in variable", "variable.language", "red", ""),
    ("Tag", "entity.name.tag", "magenta", ""),
    ("Attribute", "entity.other.attribute-name", "blue", ""),
    ("Heading", "markup.heading, entity.name.section", "accent", "bold"),
    ("Bold", "markup.bold", "fg", "bold"),
    ("Italic", "markup.italic", "fg", "italic"),
    ("Link", "markup.underline.link, string.other.link", "blue", "underline"),
    ("Code", "markup.raw, markup.inline.raw", "green", ""),
    ("Quote", "markup.quote", "muted", "italic"),
    ("Inserted", "markup.inserted", "green", ""),
    ("Deleted", "markup.deleted", "red", ""),
    ("Changed", "markup.changed", "blue", ""),
    ("Diff header", "meta.diff.header, meta.diff.range, meta.diff.index", "accent", ""),
    ("Invalid", "invalid", "red", "underline"),
]


def tmtheme(t):
    """textmate theme (syntect-based tools such as codex and bat can read this)"""
    from xml.sax.saxutils import escape

    r = roles(t)

    def entry(name, scope, settings):
        body = "".join(
            f"<key>{k}</key><string>{escape(v)}</string>" for k, v in settings.items()
        )
        head = (
            (
                f"<key>name</key><string>{escape(name)}</string><key>scope</key>"
                f"<string>{escape(scope)}</string>"
            )
            if name
            else ""
        )
        return f"    <dict>{head}<key>settings</key><dict>{body}</dict></dict>"

    items = [
        entry(
            "",
            "",
            {
                "background": r["bg"],
                "foreground": r["fg"],
                "caret": r["accent"],
                "selection": r["selection"],
                "lineHighlight": r["surface"],
                "gutterForeground": r["faint"],
                "invisibles": r["border"],
            },
        )
    ]

    for name, scope, role, style in TMTHEME_SCOPES:
        settings = {"foreground": r[role]}
        if style:
            settings["fontStyle"] = style
        items.append(entry(name, scope, settings))

    text = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">',
            f"<!-- {HEADER.format(file=t.file)} -->",
            '<plist version="1.0">',
            "<dict>",
            f"  <key>name</key><string>{t.title}</string>",
            "  <key>settings</key>",
            "  <array>",
            *items,
            "  </array>",
            "</dict>",
            "</plist>",
            "",
        ]
    )

    return {f"tmtheme/{t.name}.tmTheme": text}


def k9s(t):
    """k9s colors"""
    r = roles(t)
    lines = [
        f"# {t.title}: {HEADER.format(file=t.file)}",
        "",
        f'foreground: &foreground "{r["fg"]}"',
        'background: &background "default"',
        f'surface: &surface "{r["surface_alt"]}"',
        f'border: &border "{r["border"]}"',
        f'comment: &comment "{r["comment"]}"',
        f'ink: &ink "{r["accent_text"]}"',
        f'pink: &pink "{r["accent"]}"',
        f'mauve: &mauve "{r["magenta"]}"',
        f'red: &red "{t.colors["danger"]}"',
        f'green: &green "{r["green"]}"',
        f'yellow: &yellow "{r["yellow"]}"',
        "",
        K9S_SKIN,
    ]

    return {f"k9s/{t.name}.yaml": "\n".join(lines)}


K9S_SKIN = """\
k9s:
  body:
    fgColor: *foreground
    bgColor: *background
    logoColor: *pink
  prompt:
    fgColor: *foreground
    bgColor: *background
    suggestColor: *comment
    border:
      command: *pink
      default: *mauve
  help:
    fgColor: *foreground
    bgColor: *background
    sectionColor: *pink
    keyColor: *pink
    numKeyColor: *mauve
  info:
    fgColor: *pink
    sectionColor: *foreground
    cpuColor: *green
    memColor: *mauve
  dialog:
    fgColor: *foreground
    bgColor: *background
    buttonFgColor: *foreground
    buttonBgColor: *surface
    buttonFocusFgColor: *ink
    buttonFocusBgColor: *pink
    labelFgColor: *yellow
    fieldFgColor: *foreground
  frame:
    border:
      fgColor: *border
      focusColor: *pink
    menu:
      fgColor: *foreground
      keyColor: *pink
      numKeyColor: *pink
    crumbs:
      fgColor: *foreground
      bgColor: *surface
      activeColor: *pink
    status:
      newColor: *mauve
      modifyColor: *foreground
      addColor: *green
      pendingColor: *yellow
      errorColor: *red
      highlightColor: *pink
      killColor: *comment
      completedColor: *comment
    title:
      fgColor: *foreground
      bgColor: *background
      highlightColor: *pink
      counterColor: *mauve
      filterColor: *green
  views:
    charts:
      bgColor: *background
      defaultDialColors: [*green, *red]
      defaultChartColors: [*green, *red]
      focusFgColor: *ink
      focusBgColor: *pink
    table:
      fgColor: *foreground
      bgColor: *background
      cursorFgColor: *ink
      cursorBgColor: *pink
      markColor: *yellow
      header:
        fgColor: *foreground
        bgColor: *background
        sorterColor: *pink
        selectedSortColumnColor: *pink
    xray:
      fgColor: *foreground
      bgColor: *background
      cursorColor: *surface
      graphicColor: *pink
    yaml:
      keyColor: *pink
      colonColor: *comment
      valueColor: *foreground
    logs:
      fgColor: *foreground
      bgColor: *background
      indicator:
        fgColor: *foreground
        bgColor: *surface
        toggleOnColor: *green
        toggleOffColor: *comment
    picker:
      mainColor: *foreground
      focusColor: *pink
      shortcutColor: *pink
"""


def cliamp(t):
    """for cliamp, fg is dimmer text and bright_fg is main one"""
    r = roles(t)
    keys = {
        "bg": r["bg"],
        "accent": r["accent"],
        "bright_fg": r["fg"],
        "fg": r["comment"],
        "green": r["green"],
        "yellow": r["yellow"],
        "red": r["red"],
    }
    lines = [f"# {t.title}: {HEADER.format(file=t.file)}"]
    lines += [f'{k} = "{v}"' for k, v in keys.items()]
    return {f"cliamp/{t.name}.toml": "\n".join(lines) + "\n"}


FISH = {
    "fish_color_normal": "fg",
    "fish_color_command": "blue",
    "fish_color_keyword": "magenta",
    "fish_color_param": "fg",
    "fish_color_option": "cyan",
    "fish_color_quote": "green",
    "fish_color_redirection": "cyan",
    "fish_color_end": "accent",
    "fish_color_operator": "magenta",
    "fish_color_escape": "magenta",
    "fish_color_comment": "comment --italics",
    "fish_color_error": "danger",
    "fish_color_gray": "comment",
    "fish_color_autosuggestion": "comment",
    "fish_color_valid_path": "--underline",
    "fish_color_selection": "--background=selection",
    "fish_color_search_match": "--background=selection",
    "fish_color_cancel": "danger",
    "fish_color_cwd": "yellow",
    "fish_color_user": "red",
    "fish_color_host": "accent",
    "fish_color_host_remote": "yellow",
    "fish_color_status": "danger",
    "fish_pager_color_prefix": "accent --bold",
    "fish_pager_color_completion": "fg",
    "fish_pager_color_description": "comment",
    "fish_pager_color_progress": "comment",
    "fish_pager_color_selected_background": "--background=selection",
}


def fish(dark, light):
    """fish - chooses theme from terminal background"""
    import re

    lines = [
        "# name: 'Callie'",
        "# url: 'https://github.com/greylocklabs/themes'",
        f"# {HEADER.format(file='callie.toml and callie-light.toml')}",
    ]
    for t in (light, dark):
        r = {**roles(t), "danger": t.colors["danger"]}
        lines += ["", f"[{t.variant}]", f"# preferred_background: {t.bg[1:]}"]
        for key, value in FISH.items():
            value = re.sub(
                r"[a-z_]+", lambda m: r[m[0]][1:] if m[0] in r else m[0], value
            )
            lines.append(f"{key} {value}")
    return {"fish/callie.theme": "\n".join(lines) + "\n"}


YAZI = """\
[mgr]
cwd = {{ fg = "{accent}", bold = true }}
find_keyword = {{ fg = "{yellow}", bold = true, italic = true, underline = true }}
find_position = {{ fg = "{accent}", bg = "reset", bold = true, italic = true }}
marker_copied = {{ fg = "{green}", bg = "{green}" }}
marker_cut = {{ fg = "{danger}", bg = "{danger}" }}
marker_marked = {{ fg = "{cyan}", bg = "{cyan}" }}
marker_selected = {{ fg = "{yellow}", bg = "{yellow}" }}
count_copied = {{ fg = "{bg}", bg = "{green}" }}
count_cut = {{ fg = "{bg}", bg = "{danger}" }}
count_selected = {{ fg = "{bg}", bg = "{yellow}" }}
border_style = {{ fg = "{border}" }}

[tabs]
active = {{ fg = "{accent_text}", bg = "{accent}", bold = true }}
inactive = {{ fg = "{fg}", bg = "{surface}" }}

[mode]
normal_main = {{ fg = "{accent_text}", bg = "{accent}", bold = true }}
normal_alt = {{ fg = "{fg}", bg = "{surface}" }}
select_main = {{ fg = "{bg}", bg = "{yellow}", bold = true }}
select_alt = {{ fg = "{fg}", bg = "{surface}" }}
unset_main = {{ fg = "{bg}", bg = "{danger}", bold = true }}
unset_alt = {{ fg = "{fg}", bg = "{surface}" }}

[indicator]
parent = {{ fg = "{fg}", bg = "{surface_alt}" }}
current = {{ fg = "{accent_text}", bg = "{accent}" }}

[status]
perm_sep = {{ fg = "{comment}" }}
perm_type = {{ fg = "{blue}" }}
perm_read = {{ fg = "{yellow}" }}
perm_write = {{ fg = "{danger}" }}
perm_exec = {{ fg = "{green}" }}
progress_normal = {{ fg = "{accent}", bg = "{surface}" }}
progress_error = {{ fg = "{danger}", bg = "{surface}" }}

[which]
border = {{ fg = "{accent}" }}
cand = {{ fg = "{cyan}" }}
rest = {{ fg = "{comment}" }}
desc = {{ fg = "{magenta}" }}
separator_style = {{ fg = "{comment}" }}

[confirm]
border = {{ fg = "{accent}" }}
title = {{ fg = "{accent}" }}

[spot]
border = {{ fg = "{accent}" }}
title = {{ fg = "{accent}" }}
tbl_col = {{ fg = "{accent}" }}
tbl_cell = {{ fg = "{accent_text}", bg = "{accent}" }}

[notify]
title_info = {{ fg = "{green}" }}
title_warn = {{ fg = "{yellow}" }}
title_error = {{ fg = "{danger}" }}

[pick]
border = {{ fg = "{accent}" }}
active = {{ fg = "{accent}", bold = true }}

[input]
border = {{ fg = "{accent}" }}

[cmp]
border = {{ fg = "{accent}" }}

[tasks]
border = {{ fg = "{accent}" }}
hovered = {{ fg = "{accent}", bold = true }}

[help]
border = {{ fg = "{accent}" }}
chord = {{ fg = "{cyan}" }}
hovered = {{ fg = "{accent_text}", bg = "{accent}", bold = true }}

[filetype]
rules = [
  {{ mime = "**/image/*", fg = "{yellow}" }},
  {{ mime = "**/{{audio,video}}/*", fg = "{magenta}" }},
  # noqa: E501
  {{ mime = "**/application/{{zip,rar,7z*,tar,gzip,xz,zstd,bzip*,lzma,compress,archive,cpio,arj,xar,ms-cab*}}", fg = "{danger}" }},
  {{ mime = "**/application/{{pdf,doc,rtf}}", fg = "{cyan}" }},
  {{ mime = "vfs/{{absent,stale}}", fg = "{comment}" }},
  {{ url = "*", is = "orphan", bg = "{danger}" }},
  {{ url = "*", is = "exec", fg = "{green}" }},
  {{ url = "*", is = "dummy", bg = "{danger}" }},
  {{ url = "*/", is = "dummy", bg = "{danger}" }},
  {{ url = "*/", fg = "{blue}" }},
]
"""


def yazi(t):
    """yazi flavor - theme and textmate colors for code previews"""
    r = {**roles(t), "danger": t.colors["danger"]}
    flavor = f"# {t.title}: {HEADER.format(file=t.file)}\n\n" + YAZI.format(**r)

    return {
        f"yazi/{t.name}.yazi/flavor.toml": flavor,
        f"yazi/{t.name}.yazi/tmtheme.xml": tmtheme(t)[f"tmtheme/{t.name}.tmTheme"],
    }


ROFI = """\
* {{
    bg: {bg};
    panel: {surface};
    border-color: {border};
    fg: {fg};
    muted: {comment};
    accent: {accent};
    on-accent: {accent_text};
    urgent: {danger};
    on-urgent: {bg};

    background-color: transparent;
    text-color: @fg;
}}

window {{
    width: 640px;
    background-color: @bg;
    border: 2px;
    border-color: @accent;
    border-radius: 8px;
}}

mainbox {{
    padding: 12px;
    spacing: 10px;
}}

inputbar {{
    padding: 8px 12px;
    spacing: 8px;
    background-color: @panel;
    border-radius: 6px;
    children: [prompt, entry];
}}

prompt {{
    text-color: @accent;
}}

entry {{
    placeholder: "search";
    placeholder-color: @muted;
}}

message {{
    padding: 8px 12px;
    background-color: @panel;
    border-radius: 6px;
}}

listview {{
    lines: 10;
    scrollbar: false;
    spacing: 2px;
}}

element {{
    padding: 6px 10px;
    spacing: 10px;
    border-radius: 6px;
}}

element-icon {{
    size: 1.2em;
}}

element-text {{
    text-color: inherit;
}}

element normal.normal,
element alternate.normal {{
    text-color: @fg;
}}

element normal.urgent,
element alternate.urgent {{
    text-color: @urgent;
}}

element normal.active,
element alternate.active {{
    text-color: @accent;
}}

element selected.normal,
element selected.active {{
    background-color: @accent;
    text-color: @on-accent;
}}

element selected.urgent {{
    background-color: @urgent;
    text-color: @on-urgent;
}}
"""


def rofi(t):
    r = {**roles(t), "danger": t.colors["danger"]}
    return {
        f"rofi/{t.name}.rasi": f"/* {t.title}: {HEADER.format(file=t.file)} */\n\n"
        + ROFI.format(**r)
    }


def zathura(t):
    """colors for zathurarc"""
    r = {**roles(t), "danger": t.colors["danger"]}
    keys = {
        "default-bg": "bg",
        "default-fg": "fg",
        "statusbar-bg": "surface",
        "statusbar-fg": "fg",
        "inputbar-bg": "surface",
        "inputbar-fg": "accent",
        "notification-bg": "surface",
        "notification-fg": "fg",
        "notification-error-bg": "surface",
        "notification-error-fg": "danger",
        "notification-warning-bg": "surface",
        "notification-warning-fg": "yellow",
        "completion-bg": "surface",
        "completion-fg": "fg",
        "completion-group-bg": "bg",
        "completion-group-fg": "comment",
        "completion-highlight-bg": "accent",
        "completion-highlight-fg": "accent_text",
        "index-bg": "bg",
        "index-fg": "fg",
        "index-active-bg": "accent",
        "index-active-fg": "accent_text",
        "recolor-lightcolor": "bg",
        "recolor-darkcolor": "fg",
    }

    lines = [f"# {t.title}: {HEADER.format(file=t.file)}"]
    lines += [f'set {k} "{r[v]}"' for k, v in keys.items()]
    lines += [
        f'set highlight-color "rgba({rgb(r["yellow"])},0.4)"',
        f'set highlight-active-color "rgba({rgb(r["accent"])},0.5)"',
    ]

    return {f"zathura/{t.name}": "\n".join(lines) + "\n"}


def mako(t):
    """make global options followed by urgency sections"""
    r = {**roles(t), "danger": t.colors["danger"]}
    lines = [
        f"# {t.title}: {HEADER.format(file=t.file)}",
        f"background-color={r['surface']}",
        f"text-color={r['fg']}",
        f"border-color={r['accent']}",
        f"progress-color=over {r['surface_alt']}",
        "",
        "[urgency=low]",
        f"border-color={r['border']}",
        "",
        "[urgency=critical]",
        f"border-color={r['danger']}",
    ]

    return {f"mako/{t.name}": "\n".join(lines) + "\n"}


PORTS = [
    kitty,
    konsole,
    ghostty,
    alacritty,
    foot,
    wezterm,
    tuicr,
    herdr,
    claude_code,
    slack,
    discord,
    lazygit,
    gh_dash,
    gh_enhance,
    gogh,
    tmtheme,
    emacs,
    k9s,
    cliamp,
    yazi,
    rofi,
    zathura,
    mako,
    preview,
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="fail if a port is out of date"
    )
    args = parser.parse_args()

    names = sorted(
        p.stem
        for p in (ROOT / "palettes").glob("*.toml")
        if "terminal" in tomllib.loads(p.read_text())
    )
    files = {}

    for name in names:
        theme = Theme(name)
        for port in PORTS:
            files.update(port(theme))

    for port in (opencode, neovim, css, palette_json, youtube, fish):
        files.update(port(Theme("callie"), Theme("callie-light")))

    stale = []
    for path, text in sorted(files.items()):
        target = (ROOT / "ports" / path).resolve()
        if target.exists() and target.read_text() == text:
            continue
        stale.append(path)
        if not args.check:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)

    if args.check and stale:
        sys.exit("out of date, run scripts/generate.py: " + ", ".join(stale))

    if not args.check:
        print(
            "\n".join(
                f"wrote {(ROOT / 'ports' / p).resolve().relative_to(ROOT)}"
                for p in stale
            )
            or "ports are up to date"
        )


if __name__ == "__main__":
    main()
