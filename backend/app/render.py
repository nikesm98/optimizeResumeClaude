"""Turn a checked draft into one-page PDFs with LaTeX, then inspect the result."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .store import ROOT

VENDOR = ROOT / "backend" / "vendor"
LETTER = ROOT / "assets" / "letter"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))


class RenderError(RuntimeError):
    pass


SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{",
           "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "[": "{[}", "]": "{]}"}


def esc(text):
    return "".join(SPECIAL.get(c, c) for c in text if c.isprintable())


CV_HEAD = r"""\documentclass[10pt,a4paper]{article}
\usepackage[a4paper,top=1.0cm,bottom=1.2cm,left=1.25cm,right=1.25cm]{geometry}
\usepackage{fontspec}
% Kerning off: kerned pairs extract as 'T echnologies' in the text an ATS reads
\setmainfont{texgyreheros}[Extension=.otf,Kerning=Off,UprightFont=*-regular,BoldFont=*-bold,
  ItalicFont=*-italic,BoldItalicFont=*-bolditalic]
\usepackage{xcolor}
\usepackage{titlesec}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\definecolor{headblue}{RGB}{31,78,121}
\definecolor{subgray}{RGB}{90,90,90}
\pagestyle{empty}
\AtBeginDocument{\fontsize{9.5}{11.4}\selectfont}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0pt}
% Fixed word spaces: squeezed ones disappear when an ATS extracts the text
\newcommand{\fixspace}{\spaceskip=0.278em\relax}
\titleformat{\section}{\color{headblue}\large\bfseries\fixspace}{}{0pt}{\MakeUppercase}[{\color{headblue}\titlerule[0.8pt]}]
\titlespacing*{\section}{0pt}{5.5pt}{3pt}
\setlist[itemize]{leftmargin=1.1em,label=\textbullet,itemsep=0.5pt,parsep=0pt,topsep=1pt,partopsep=0pt}
\newcommand{\entry}[4]{{\textbf{#1}\hfill\textit{#2}}\\{\color{subgray}\textit{#3}\hfill\textit{#4}}\par}
\newcommand{\tech}[1]{{\textit{Technologies / Skills Used:} #1}\par\vspace{4pt}}
\begin{document}
\raggedright\hyphenpenalty=10000\exhyphenpenalty=10000\fixspace
"""


def cv_tex(draft, prof):
    me = prof["identity"]
    info = {e["id"]: e for e in prof["entries"]}
    link = lambda url: rf"\href{{https://{esc(url)}}}{{{esc(url)}}}"
    contact = [esc(me["phone"])] if me.get("phone") else []
    if me.get("email"):
        contact.append(rf"\href{{mailto:{esc(me['email'])}}}{{{esc(me['email'])}}}")
    contact += [link(me[k]) for k in ("linkedin", "github") if me.get(k)]
    if me.get("location"):
        contact.append(esc(me["location"]))
    out = [CV_HEAD, r"\begin{center}",
           rf"{{\fontsize{{24}}{{28}}\selectfont\bfseries\fixspace\color{{headblue}}{esc(me['name'])}}}\\[3pt]",
           rf"{{\color{{headblue}}\textit{{{esc(draft['headline'])}}}}}\\[2pt]",
           r" \textbullet{} ".join(contact), r"\end{center}", r"\vspace{-6pt}",
           r"\section{Professional Summary}", esc(draft["summary"]) + r"\par"]

    def block(entry):
        e = info[entry["entry_id"]]
        if e["type"] == "project":
            out.append(rf"\entry{{{esc(e['title'])}}}{{{esc(e['dates'])}}}{{{esc(e.get('subtitle', ''))}}}{{}}")
        else:
            label = {"job": "Full-time", "internship": "Internship"}.get(e["type"], "Student role")
            out.append(rf"\entry{{{esc(e['title'])} | {label}}}{{{esc(e['dates'])}}}{{{esc(e['org'])}}}{{{esc(e.get('location', ''))}}}")
        out.append(r"\begin{itemize}")
        out.extend(rf"\item {esc(b['text'])}" for b in entry["bullets"])
        out.append(r"\end{itemize}")
        if entry["tech"]:
            out.append(rf"\tech{{{esc(', '.join(entry['tech']))}}}")

    order = {e["id"]: i for i, e in enumerate(prof["entries"])}
    jobs = sorted((e for e in draft["entries"] if info[e["entry_id"]]["type"] != "project"), key=lambda e: order[e["entry_id"]])
    projects = [e for e in draft["entries"] if info[e["entry_id"]]["type"] == "project"]
    for title, group in (("Work Experience", jobs), ("Projects", projects)):
        if group:
            out.append(rf"\section{{{title}}}")
            for entry in group:
                block(entry)
    if draft["skills"]:
        out.append(r"\section{Skills}")
        out.append("\\\\\n".join(rf"\textbf{{{esc(g['label'])}:}} {esc(', '.join(g['items']))}" for g in draft["skills"]))
    if prof["education"]:
        out.append(r"\section{Education}")
        out.append("\\vspace{3pt}\n".join(
            rf"\entry{{{esc(e['school'])} | \textit{{{esc(e['location'])}}}}}{{{esc(e['dates'])}}}{{{esc(e['degree'])}}}{{{esc(e['result'])}}}"
            for e in prof["education"]))
    if prof["certifications"]:
        out += [r"\section{Certifications}", r" \textbullet{} ".join(esc(c) for c in prof["certifications"])]
    return "\n".join(out + [r"\end{document}", ""])


def letter_tex(draft, prof):
    me, letter = prof["identity"], draft["letter"]
    para = lambda text: rf"\lettercontent{{{esc(text)}}}"
    contact = " | ".join(esc(me[k]) for k in ("email", "phone", "linkedin") if me.get(k))
    items = "\n".join(rf"\item \textbf{{{esc(b['label'])}:}} {esc(b['text'])}" for b in letter["bullets"])
    bullets = "" if not items else "\n".join([
        r"{\raggedright\fontspec[Path = OpenFonts/fonts/raleway/, BoldFont = Raleway-Bold]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont",
        r"\begin{itemize}", items, r"\end{itemize}\par}", r"\vspace{6pt}"])
    parts = [r"\documentclass[]{cover}", r"\pagestyle{empty}", r"\begin{document}",
             rf"\namesection{{}}{{\Huge{{{esc(me['name'])}}}}}{{{contact} }}", r"\currentdate{\today}",
             para("Dear Hiring Manager,"), para(letter["opening"]), para(letter["motivation"]), bullets]
    parts += [para(letter[k]) for k in ("gaps", "closing") if letter[k]]
    parts += [r"\begin{flushright}", r"\closing{Kind regards,}", rf"\signature{{{esc(me['name'])}}}",
              r"\end{flushright}", r"\end{document}", ""]
    return "\n".join(parts)


def compile_tex(tex, engine, out_pdf):
    exe = shutil.which(engine)
    if not exe:
        raise RenderError(f"{engine} was not found. Install MiKTeX or TeX Live.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = str(Path(tmp).resolve())  # LaTeX cannot read Windows short names such as NIKHIL~1
        source = Path(tmp) / "doc.tex"
        source.write_text(tex, encoding="utf-8")
        # Runs in the letter assets folder because cover.cls loads its fonts by relative path.
        try:
            run = subprocess.run([exe, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                                  f"-output-directory={tmp}", str(source)],
                                 cwd=LETTER, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        except subprocess.TimeoutExpired:
            raise RenderError("Building the PDF took too long.")
        built = Path(tmp) / "doc.pdf"
        if run.returncode or not built.exists():
            lines = [x for x in run.stdout.splitlines() if x.startswith("!")]
            raise RenderError("The PDF could not be built. " + " ".join(lines[:2])[:300])
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(built, out_pdf)
        out_pdf.with_suffix(".tex").write_text(tex, encoding="utf-8")


def inspect(pdf):
    """Page count, extracted text, empty space at the bottom, and problems found."""
    from pypdf import PdfReader
    from verify_pdf import extract_text_layer, find_non_ascii_date_ranges
    pages = len(PdfReader(str(pdf)).pages)
    text = extract_text_layer(pdf)
    text = text if isinstance(text, str) else next(x for x in text if isinstance(x, str) and len(x) > 40)
    problems = []
    if "(cid:" in text or "\ufffd" in text:
        problems.append("Some characters cannot be read by an ATS.")
    if find_non_ascii_date_ranges(text):
        problems.append("A date range uses a dash some ATS systems drop.")
    glued = [w for w in text.split() if len(w) > 34 and not re.search(r"[/@.]\w+/|linkedin|github|http", w)]
    if glued:
        problems.append(f"Words run together when extracted: {glued[0][:50]}")
    layout = subprocess.run([sys.executable, str(VENDOR / "verify_layout.py"), str(pdf)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    empty = re.search(r"bottom \d+pt \((\d+)%\)", layout.stdout)
    return {"pages": pages, "text": text, "empty_percent": int(empty.group(1)) if empty else None, "problems": problems}
