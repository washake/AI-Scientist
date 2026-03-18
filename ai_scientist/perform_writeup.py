import argparse
import json
import os
import os.path as osp
import re
import shutil
import subprocess
from typing import Optional, Tuple

from ai_scientist.generate_ideas import search_for_papers
from ai_scientist.llm import get_response_from_llm, extract_json_between_markers, create_client, AVAILABLE_LLMS
from ai_scientist import loop_config


# 读写 LaTeX 时统一用 UTF-8，非法字节用 errors=replace 避免 decode 报错（如 LLM 写入特殊字符）
TEX_OPEN_READ = {"encoding": "utf-8", "errors": "replace"}
TEX_OPEN_WRITE = {"encoding": "utf-8"}


# GENERATE LATEX
def generate_latex(coder, folder_name, pdf_file, timeout=30, num_error_corrections=5):
    folder = osp.abspath(folder_name)
    cwd = osp.join(folder, "latex")  # Fixed potential issue with path
    writeup_file = osp.join(cwd, "template.tex")

    # Check all references are valid and in the references.bib file
    with open(writeup_file, "r", **TEX_OPEN_READ) as f:
        tex_text = f.read()
    cites = re.findall(r"\\cite[a-z]*{([^}]*)}", tex_text)
    references_bib = re.search(
        r"\\begin{filecontents}{references.bib}(.*?)\\end{filecontents}",
        tex_text,
        re.DOTALL,
    )
    if references_bib is None:
        # `coder` may accidentally remove the `references.bib` filecontents block.
        # If that happens, the old behavior returned early and skipped LaTeX compilation,
        # causing downstream review to fail due to missing PDFs.
        print(
            "Warning: No references.bib found in template.tex; trying to restore it from base template.",
            flush=True,
        )
        try:
            # folder_name is typically: results/<experiment>/<idea_dir>
            experiment_name = osp.basename(osp.dirname(folder))
            base_template_path = osp.join(
                "templates", experiment_name, "latex", "template.tex"
            )
            if osp.exists(base_template_path):
                with open(base_template_path, "r", **TEX_OPEN_READ) as f:
                    base_tex_text = f.read()
                restored = re.search(
                    r"\\begin{filecontents}{references.bib}(.*?)\\end{filecontents}",
                    base_tex_text,
                    re.DOTALL,
                )
                if restored is not None:
                    restored_block = restored.group(0)
                    if "\\begin{document}" in tex_text:
                        tex_text = tex_text.replace(
                            "\\begin{document}", f"{restored_block}\n\n\\begin{document}"
                        )
                    else:
                        tex_text = f"{restored_block}\n\n{tex_text}"
                    with open(writeup_file, "w", **TEX_OPEN_WRITE) as f:
                        f.write(tex_text)
                    # Re-search within the possibly modified tex_text.
                    references_bib = re.search(
                        r"\\begin{filecontents}{references.bib}(.*?)\\end{filecontents}",
                        tex_text,
                        re.DOTALL,
                    )
                    print("Restored references.bib from base template.", flush=True)
                else:
                    print(
                        f"Base template has no references.bib block: {base_template_path}",
                        flush=True,
                    )
            else:
                print(f"Base template not found: {base_template_path}", flush=True)
        except Exception as e:
            print(f"Failed to restore references.bib: {e}", flush=True)

    if references_bib is not None:
        bib_text = references_bib.group(1)
        cites = [cite.strip() for item in cites for cite in item.split(",")]
        for cite in cites:
            if cite not in bib_text:
                print(f"Reference {cite} not found in references.")
                prompt = f"""Reference {cite} not found in references.bib. Is this included under a different name?
If so, please modify the citation in template.tex to match the name in references.bib at the top. Otherwise, remove the cite."""
                coder.run(prompt)
    else:
        # If we still can't find references.bib, we will proceed with compilation anyway.
        # This is preferable to returning early and failing later during review.
        print(
            "Warning: references.bib still missing after restore attempt; skipping cite validation and proceeding.",
            flush=True,
        )

    # Check all included figures are actually in the directory.
    with open(writeup_file, "r", **TEX_OPEN_READ) as f:
        tex_text = f.read()
    referenced_figs = re.findall(r"\\includegraphics.*?{(.*?)}", tex_text)
    all_figs = [f for f in os.listdir(folder) if f.endswith(".png")]
    for figure in referenced_figs:
        if figure not in all_figs:
            print(f"Figure {figure} not found in directory.")
            prompt = f"""The image {figure} not found in the directory. The images in the directory are: {all_figs}.
Please ensure that the figure is in the directory and that the filename is correct. Check the notes to see what each figure contains."""
            coder.run(prompt)

    # Remove duplicate figures.
    with open(writeup_file, "r", **TEX_OPEN_READ) as f:
        tex_text = f.read()
    referenced_figs = re.findall(r"\\includegraphics.*?{(.*?)}", tex_text)
    duplicates = {x for x in referenced_figs if referenced_figs.count(x) > 1}
    if duplicates:
        for dup in duplicates:
            print(f"Duplicate figure found: {dup}.")
            prompt = f"""Duplicate figures found: {dup}. Ensure any figure is only included once.
If duplicated, identify the best location for the figure and remove any other."""
            coder.run(prompt)

    # Remove duplicate section headers.
    with open(writeup_file, "r", **TEX_OPEN_READ) as f:
        tex_text = f.read()
    sections = re.findall(r"\\section{([^}]*)}", tex_text)
    duplicates = {x for x in sections if sections.count(x) > 1}
    if duplicates:
        for dup in duplicates:
            print(f"Duplicate section header found: {dup}")
            prompt = f"""Duplicate section header found: {dup}. Ensure any section header is declared once.
If duplicated, identify the best location for the section header and remove any other."""
            coder.run(prompt)

    # Iteratively fix any LaTeX bugs
    for i in range(num_error_corrections):
        # Filter trivial bugs in chktex（subprocess + utf-8/replace 避免工具输出非 UTF-8 导致 decode 报错）
        try:
            res = subprocess.run(
                ["chktex", writeup_file, "-q", "-n2", "-n24", "-n13", "-n1"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            check_output = (res.stdout or "") + (res.stderr or "")
        except Exception:
            check_output = ""
        if check_output:
            prompt = f"""Please fix the following LaTeX errors in `template.tex` guided by the output of `chktek`:
{check_output}.

Make the minimal fix required and do not remove or change any packages.
Pay attention to any accidental uses of HTML syntax, e.g. </end instead of \\end.
"""
            coder.run(prompt)
        else:
            break
    compile_latex(cwd, pdf_file, timeout=timeout)


def compile_latex(cwd, pdf_file, timeout=30):
    print("GENERATING LATEX")

    commands = [
        ["pdflatex", "-interaction=nonstopmode", "template.tex"],
        ["bibtex", "template"],
        ["pdflatex", "-interaction=nonstopmode", "template.tex"],
        ["pdflatex", "-interaction=nonstopmode", "template.tex"],
    ]

    for command in commands:
        try:
            result = subprocess.run(
                command,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
            )
            print("Standard Output:\n", result.stdout)
            print("Standard Error:\n", result.stderr)
        except subprocess.TimeoutExpired:
            print(f"Latex timed out after {timeout} seconds")
        except subprocess.CalledProcessError as e:
            print(f"Error running command {' '.join(command)}: {e}")

    print("FINISHED GENERATING LATEX")

    # Attempt to move the PDF to the desired location
    try:
        shutil.move(osp.join(cwd, "template.pdf"), pdf_file)
    except FileNotFoundError:
        print("Failed to rename PDF.")


per_section_tips = {
    "Abstract": """
Writing pattern (IEEE TMC style): one paragraph, dense but readable.

Include these elements in order:
- Context: what system/task (networking for federated learning) and why it matters.
- Gap: what is missing in existing work (e.g., unreliable access, delay/jitter, intermittency, resource coupling, non-IID).
- Our idea: name the proposed framework/scheme and its core modules (2–3 items).
- Technical approach: name the key tools (e.g., convex reformulation/SCA/Lyapunov/queueing/HSMM) without derivation.
- Results: 1–2 quantitative highlights (e.g., accuracy gain, delay reduction) + what baseline it beats.

Keywords to emphasize: networking–learning coupling, access control, reliability, delay/jitter, convergence.
""",

    "Introduction": """
Writing pattern (IEEE TMC style): start broad, then narrow to the exact problem; clearly list challenges and contributions.

Recommended flow:
1) Background and motivation (IoT/edge learning; FL benefits; why networking becomes the bottleneck).
2) Problem statement: what we optimize (learning rate / convergence) via what networking levers (access control, scheduling, topology, deployment, protocol).
3) Challenges (explicitly enumerate 2–4): e.g., (i) time-varying channel + finite resources; (ii) delay/jitter constraints; (iii) intermittent participation; (iv) biased aggregation due to packet loss/staleness.
4) Our solution: summarize the proposed design at high level (modules and what each module does).
5) Contributions: 3–5 bullet points, each with a strong verb (formulate/derive/design/prove/implement/evaluate).
6) Paper organization: one short paragraph.

Keywords to emphasize: access control, deterministic scheduling, reliability-aware aggregation, provable convergence, end-to-end latency.
""",

    "Related Work": """
Writing pattern (IEEE TMC style): organize by themes; compare/contrast; end with a gap statement.

Structure suggestion (3–5 short paragraphs):
- Networking-aware FL over wireless: client selection/resource allocation under PER and bandwidth limits.
- Deterministic/time-sensitive networking for learning traffic: slot scheduling, CQF/TSN-style guarantees.
- Cooperation/relaying for intermittent devices: D2D/UAV relays, reliability-aware weighting.
- Non-IID mitigation with communication constraints: how networking interacts with bias/staleness.

For each theme: state what they optimize, key assumptions, and why it is insufficient for our setting (e.g., ignores energy/jitter, assumes static channels, overlooks sampling bias).
End with: “These gaps motivate our …”

Do not just summarize papers—explicitly contrast assumptions and objectives.
""",

    "Literature Review": """
(Alternative key for the same content as Related Work.)
Use the same guidance as `Related Work`, but keep it concise and theme-based.
""",

    "Background": """
In our current IEEE template, this section should be used as a *hybrid* of preliminaries plus the front part of system modeling.

Include:
- FL preliminaries and notation (global objective, local updates, aggregation; define rounds and client set).
- Networking preliminaries needed later (access model, scheduling notion, reliability/packet success, basic delay/jitter definitions).
- Key coupling intuition: how packet loss, delay, and staleness distort aggregation and convergence.

Writing pattern: define notation cleanly; keep prose short; add a small number of equations (only what you use later).
Keywords: non-IID, client drift, staleness, reliability, queueing delay.
""",

    "System Model": """
Writing pattern (IEEE TMC style): begin with a short paragraph referencing a figure (if any), then define sets/variables precisely.

Include (with clear notation):
- Entities: server/BS/edge, clients (IoT devices), optional relays (UAV/D2D), and topology assumptions.
- Access control model: random access / scheduled access; what is the decision each round.
- Communication model: SINR (or proxy), PER/success probability, finite-blocklength if used, and traffic/service model (queues).
- Learning model: what counts as a successful update; how failed/late updates are treated (drop, staleness weight, replay).

End with a short paragraph that states what variables are controllable.
Keywords: success probability, slot/RB budget, energy, jitter.
""",

    "Problem Formulation": """
Writing pattern (IEEE TMC style): define objective + constraints, then discuss why it is hard.

Include:
- Coupling metric: map networking variables (success prob, delay, jitter, sampling) to a learning surrogate (expected optimality gap, effective stepsize, convergence bound term).
- Decision variables: access probabilities/scheduling, RB/slot allocation, power/blocklength, relay selection.
- Constraints: bandwidth/RB/slot budget, power/energy, delay/jitter, fairness/unbiased aggregation.
- Complexity statement: non-convexity, mixed-integer, temporal coupling, partial observability.

End with: “Next we propose …”
Keywords: joint optimization, constrained scheduling, convergence bound.
""",

    "Method": """
In our IEEE template, this corresponds to `Proposed Method`.

Writing pattern: modular design + math support (lemmas/theorems) + an implementable algorithm.

Include:
- High-level overview: 2–3 modules (e.g., access control, resource allocation, reliability-aware weighting/relay).
- Key derivations: show the main reformulation/approximation that makes the problem solvable (e.g., convex reformulation, SCA, Lyapunov drift, Gauss–Seidel block updates).
- Algorithm: step-by-step procedure with inputs/outputs; state convergence/complexity guarantees if you have them.
- Practical notes: what is computed at server vs clients; what info is required (CSI/queue state).

Keep sentences short; avoid long proofs in the main text—only state the main results.
Keywords: SCA, Lyapunov, block coordinate descent, stability.
""",

    "Proposed Method": """
(Alternative key.) Use the same guidance as `Method`.
""",

    "Experimental Setup": """
In our IEEE template, this corresponds to the first half of `Performance Evaluation`.

Writing pattern: precise, reproducible settings; no imagined hardware.

Include:
- Dataset/model/task and non-IID partition rule.
- Network scenario: number of clients, RB/slot budgets, access scheme, channel/PER model, burst traffic model, intermittency model.
- Baselines: (i) random access, (ii) PER-minimizing scheduling, (iii) static reservation / EDF, (iv) no-relay / fixed-weight FedAvg.
- Hyperparameters and training protocol: rounds, local epochs, batch size, learning rate schedule.

Keywords: baselines, fairness, reproducibility.
""",

    "Performance Evaluation": """
(Alternative key.) Use the same guidance as `Experimental Setup`, and include the evaluation metrics list.
""",

    "Results": """
In our IEEE template, this corresponds to `Results and Discussion`.

Writing pattern (IEEE TMC style): start with headline result, then explain why; include sensitivity/ablation; close with insights.

Include:
- Overall performance: convergence curves + final accuracy/loss; communication delay/jitter violation; update success rate.
- Trade-offs: accuracy vs delay/energy, especially under burst traffic and intermittency.
- Ablations: remove each module (e.g., no access optimization, no relay, fixed weights) and show degradation.
- Robustness: vary RB/slot budgets, burst intensity, intermittency probability, jitter constraint.
- Short discussion: why the proposed networking design improves convergence (connect back to the coupling metric).

Only report numbers that exist in logs/figures; do not invent new results.
Keywords: convergence speed, robustness, ablation.
""",

    "Results and Discussion": """
(Alternative key.) Use the same guidance as `Results`.
""",

    "Conclusion": """
Writing pattern (IEEE TMC style): short and decisive.

Include:
- One-sentence recap of the problem (networking for FL, convergence under constraints).
- One-sentence recap of the method (what was jointly optimized and how).
- 2–3 key takeaways (what networking lever mattered most and why).
- Future work: 1–2 concrete directions (e.g., richer queueing/HSMM models, tighter convergence analysis, real testbed).

Keywords: takeaway, limitation, future work.
""",
}

error_list = """- Unenclosed math symbols
- Only reference figures that exist in our directory
- Use LaTeX for special characters (e.g. na\\"{{\\i}}ve not naïve, \\cite not raw Unicode) so edits apply correctly
- LaTeX syntax errors
- Numerical results that do not come from explicit experiments and logs
- Repeatedly defined figure labels
- References to papers that are not in the .bib file, DO NOT ADD ANY NEW CITATIONS!
- Unnecessary verbosity or repetition, unclear text
- Results or insights in the `notes.txt` that have not yet need included
- Any relevant figures that have not yet been included in the text
- Closing any \\begin{{figure}} with a \\end{{figure}} and \\begin{{table}} with a \\end{{table}}, etc.
- Duplicate headers, e.g. duplicated \\section{{Introduction}} or \\end{{document}}
- Unescaped symbols, e.g. shakespeare_char should be shakespeare\\_char in text
- Incorrect closing of environments, e.g. </end{{figure}}> instead of \\end{{figure}}
"""

refinement_prompt = (
    """Great job! Now criticize and refine only the {section} that you just wrote.
Make this complete in this pass, do not leave any placeholders.

Pay particular attention to fixing any errors such as:
"""
    + error_list
)

second_refinement_prompt = (
    """Criticize and refine the {section} only. Recall the advice:
{tips}
Make this complete in this pass, do not leave any placeholders.

Pay attention to how it fits in with the rest of the paper.
Identify any redundancies (e.g. repeated figures or repeated text), if there are any, decide where in the paper things should be cut.
Identify where we can save space, and be more concise without weakening the message of the text.
Fix any remaining errors as before:
"""
    + error_list
)

# CITATION HELPERS
citation_system_msg = """You are an ambitious AI PhD student who is looking to publish a paper that will contribute significantly to the field.
You have already written an initial draft of the paper and now you are looking to add missing citations to related papers throughout the paper.
The related work section already has some initial comments on which papers to add and discuss.

Focus on completing the existing write-up and do not add entirely new elements unless necessary.
Ensure every point in the paper is substantiated with sufficient evidence.
Feel free to add more cites to a particular point if there is only one or two references.
Ensure no paper is cited without a corresponding reference in the `references.bib` file.
Ensure each paragraph of the related work has sufficient background, e.g. a few papers cited.
You will be given access to the Semantic Scholar API, only add citations that you have found using the API.
Aim to discuss a broad range of relevant papers, not just the most popular ones.
Make sure not to copy verbatim from prior literature to avoid plagiarism.

You will be prompted to give a precise description of where and how to add the cite, and a search query for the paper to be cited.
Finally, you will select the most relevant cite from the search results (top 10 results will be shown).
You will have {total_rounds} rounds to add to the references, but do not need to use them all.

DO NOT ADD A CITATION THAT ALREADY EXISTS!"""

citation_first_prompt = '''Round {current_round}/{total_rounds}:

You have written this LaTeX draft so far:

"""
{draft}
"""

Identify the most important citation that you still need to add, and the query to find the paper.

Respond in the following format:

THOUGHT:
<THOUGHT>

RESPONSE:
```json
<JSON>
```

In <THOUGHT>, first briefly reason over the paper and identify where citations should be added.
If no more citations are needed, add "No more citations needed" to your thoughts.
Do not add "No more citations needed" if you are adding citations this round.

In <JSON>, respond in JSON format with the following fields:
- "Description": A precise description of the required edit, along with the proposed text and location where it should be made.
- "Query": The search query to find the paper (e.g. attention is all you need).

Ensure the description is sufficient to make the change without further context. Someone else will make the change.
The query will work best if you are able to recall the exact name of the paper you are looking for, or the authors.
This JSON will be automatically parsed, so ensure the format is precise.'''

citation_second_prompt = """Search has recovered the following articles:

{papers}

Respond in the following format:

THOUGHT:
<THOUGHT>

RESPONSE:
```json
<JSON>
```

In <THOUGHT>, first briefly reason over the search results and identify which citation best fits your paper and the location is to be added at.
If none are appropriate, add "Do not add any" to your thoughts.

In <JSON>, respond in JSON format with the following fields:
- "Selected": A list of the indices of the selected papers to be cited, e.g. "[0, 1]". Can be "[]" if no papers are selected. This must be a string.
- "Description": Update the previous description of the required edit if needed. Ensure that any cites precisely match the name in the bibtex!!!

Do not select papers that are already in the `references.bib` file at the top of the draft, or if the same citation exists under a different name.
This JSON will be automatically parsed, so ensure the format is precise."""


def get_citation_aider_prompt(
        client, model, draft, current_round, total_rounds, engine="semanticscholar"
) -> Tuple[Optional[str], bool]:
    msg_history = []
    try:
        text, msg_history = get_response_from_llm(
            citation_first_prompt.format(
                draft=draft, current_round=current_round, total_rounds=total_rounds
            ),
            client=client,
            model=model,
            system_message=citation_system_msg.format(total_rounds=total_rounds),
            msg_history=msg_history,
        )
        if "No more citations needed" in text:
            print("No more citations needed.")
            return None, True

        ## PARSE OUTPUT
        json_output = extract_json_between_markers(text)
        assert json_output is not None, "Failed to extract JSON from LLM output"
        query = json_output["Query"]
        papers = search_for_papers(query, engine=engine)
    except Exception as e:
        print(f"Error: {e}")
        return None, False

    if papers is None:
        print("No papers found.")
        return None, False

    paper_strings = []
    for i, paper in enumerate(papers):
        paper_strings.append(
            """{i}: {title}. {authors}. {venue}, {year}.\nAbstract: {abstract}""".format(
                i=i,
                title=paper["title"],
                authors=paper["authors"],
                venue=paper["venue"],
                year=paper["year"],
                abstract=paper["abstract"],
            )
        )
    papers_str = "\n\n".join(paper_strings)

    try:
        text, msg_history = get_response_from_llm(
            citation_second_prompt.format(
                papers=papers_str,
                current_round=current_round,
                total_rounds=total_rounds,
            ),
            client=client,
            model=model,
            system_message=citation_system_msg.format(total_rounds=total_rounds),
            msg_history=msg_history,
        )
        if "Do not add any" in text:
            print("Do not add any.")
            return None, False
        ## PARSE OUTPUT
        json_output = extract_json_between_markers(text)
        assert json_output is not None, "Failed to extract JSON from LLM output"
        desc = json_output["Description"]
        selected_papers = json_output["Selected"]
        selected_papers = str(selected_papers)

        # convert to list
        if selected_papers != "[]":
            selected_papers = list(map(int, selected_papers.strip("[]").split(",")))
            assert all(
                [0 <= i < len(papers) for i in selected_papers]
            ), "Invalid paper index"
            bibtexs = [papers[i]["citationStyles"]["bibtex"] for i in selected_papers]
            bibtex_string = "\n".join(bibtexs)
        else:
            return None, False

    except Exception as e:
        print(f"Error: {e}")
        return None, False

    # Add citation to draft
    aider_format = '''The following citations have just been added to the end of the `references.bib` file definition at the top of the file:
"""
{bibtex}
"""
You do not need to add them yourself.
ABSOLUTELY DO NOT ADD IT AGAIN!!!

Make the proposed change to the draft incorporating these new cites:
{description}

Use your judgment for whether these should be cited anywhere else.
Make sure that any citation precisely matches the name in `references.bib`. Change its name to the correct name in the bibtex if needed.
Ensure the citation is well-integrated into the text.'''

    aider_prompt = (
            aider_format.format(bibtex=bibtex_string, description=desc)
            + """\n You must use \cite or \citet to reference papers, do not manually type out author names."""
    )
    return aider_prompt, False


# PERFORM WRITEUP
def perform_writeup(
        idea, folder_name, coder, cite_client, cite_model, num_cite_rounds=None, engine="semanticscholar"
):
    # 默认使用集中配置中的引用轮数
    if num_cite_rounds is None:
        num_cite_rounds = loop_config.CITATION_ROUNDS
    # CURRENTLY ASSUMES LATEX
    print(f"[WRITEUP] Starting writeup for idea: {idea.get('Name', 'unknown')}", flush=True)
    abstract_prompt = f"""We've provided the `latex/template.tex` file to the project. We will be filling it in section by section.

First, please fill in the "Title" and "Abstract" sections of the writeup.

Some tips are provided below:
{per_section_tips["Abstract"]}

Before every paragraph, please include a brief description of what you plan to write in that paragraph in a comment.

Be sure to first name the file and use *SEARCH/REPLACE* blocks to perform these edits.
"""
    print("[WRITEUP] Filling Title and Abstract...", flush=True)
    coder_out = coder.run(abstract_prompt)
    coder_out = coder.run(
        refinement_prompt.format(section="Abstract")
        .replace(r"{{", "{")
        .replace(r"}}", "}")
    )
    for section in [
        "Introduction",
        "Background",
        "Method",
        "Experimental Setup",
        "Results",
        "Conclusion",
    ]:
        section_prompt = f"""Please fill in the {section} of the writeup. Some tips are provided below:
{per_section_tips[section]}

Be sure to use \cite or \citet where relevant, referring to the works provided in the file.
Do not cite anything that is not already in `references.bib`. Do not add any new entries to this.

Keep the experimental results (figures and tables) only in the Results section, and make sure that any captions are filled in.
In this pass, do not reference anything in later sections of the paper.

Before every paragraph, please include a brief description of what you plan to write in that paragraph in a comment.

Be sure to first name the file and use *SEARCH/REPLACE* blocks to perform these edits.
"""
        print(f"[WRITEUP] Filling section: {section}...", flush=True)
        coder_out = coder.run(section_prompt)
        coder_out = coder.run(
            refinement_prompt.format(section=section)
            .replace(r"{{", "{")
            .replace(r"}}", "}")
        )

    # SKETCH THE RELATED WORK
    section_prompt = f"""Please fill in the Related Work of the writeup. Some tips are provided below:

{per_section_tips["Related Work"]}

For this section, very briefly sketch out the structure of the section, and clearly indicate what papers you intend to include.
Do this all in LaTeX comments using %.
The related work should be concise, only plan to discuss the most relevant work.
Do not modify `references.bib` to add any new citations, this will be filled in at a later stage.

Be sure to first name the file and use *SEARCH/REPLACE* blocks to perform these edits.
"""
    print("[WRITEUP] Sketching Related Work structure...", flush=True)
    coder_out = coder.run(section_prompt)

    # Fill paper with cites.
    for cite_round in range(num_cite_rounds):
        print(f"[WRITEUP] Citation round {cite_round + 1}/{num_cite_rounds}...", flush=True)
        with open(osp.join(folder_name, "latex", "template.tex"), "r", **TEX_OPEN_READ) as f:
            draft = f.read()
        # 使用当前轮次索引 cite_round，而不是未定义的 `_`
        prompt, done = get_citation_aider_prompt(
            cite_client, cite_model, draft, cite_round, num_cite_rounds, engine=engine
        )
        if done:
            break
        if prompt is not None:
            # extract bibtex string
            bibtex_string = prompt.split('"""')[1]
            # insert this into draft before the "\end{filecontents}" line
            search_str = r"\end{filecontents}"
            draft = draft.replace(search_str, f"{bibtex_string}{search_str}")
            with open(osp.join(folder_name, "latex", "template.tex"), "w", **TEX_OPEN_WRITE) as f:
                f.write(draft)
            coder_out = coder.run(prompt)

    print("[WRITEUP] Refining Related Work...", flush=True)
    coder_out = coder.run(
        refinement_prompt.format(section="Related Work")
        .replace(r"{{", "{")
        .replace(r"}}", "}")
    )

    ## SECOND REFINEMENT LOOP
    coder.run(
        """Great job! Now that there is a complete draft of the entire paper, let's refine each section again.
First, re-think the Title if necessary. Keep this concise and descriptive of the paper's concept, but try by creative with it."""
    )
    for section in [
        "Abstract",
        "Related Work",
        "Introduction",
        "Background",
        "Method",
        "Experimental Setup",
        "Results",
        "Conclusion",
    ]:
        print(f"[WRITEUP] Second-pass refinement for section: {section}...", flush=True)
        coder_out = coder.run(
            second_refinement_prompt.format(
                section=section, tips=per_section_tips[section]
            )
            .replace(r"{{", "{")
            .replace(r"}}", "}")
        )

    print("[WRITEUP] Generating final PDF with LaTeX...", flush=True)
    generate_latex(coder, folder_name, f"{folder_name}/{idea['Name']}.pdf")


if __name__ == "__main__":
    from aider.coders import Coder
    from aider.models import Model
    from aider.io import InputOutput
    import json

    parser = argparse.ArgumentParser(description="Perform writeup for a project")
    parser.add_argument("--folder", type=str)
    parser.add_argument("--no-writing", action="store_true", help="Only generate")
    parser.add_argument(
        "--model",
        type=str,
        default="gpt-4o-2024-05-13",
        choices=AVAILABLE_LLMS,
        help="Model to use for AI Scientist.",
    )
    parser.add_argument(
        "--engine",
        type=str,
        default="semanticscholar",
        choices=["semanticscholar", "openalex"],
        help="Scholar engine to use.",
    )
    args = parser.parse_args()
    client, client_model = create_client(args.model)
    print("Make sure you cleaned the Aider logs if re-generating the writeup!")
    folder_name = args.folder
    idea_name = osp.basename(folder_name)
    exp_file = osp.join(folder_name, "experiment.py")
    vis_file = osp.join(folder_name, "plot.py")
    notes = osp.join(folder_name, "notes.txt")
    model = args.model
    writeup_file = osp.join(folder_name, "latex", "template.tex")
    ideas_file = osp.join(folder_name, "ideas.json")
    with open(ideas_file, "r") as f:
        ideas = json.load(f)
    for idea in ideas:
        if idea["Name"] in idea_name:
            print(f"Found idea: {idea['Name']}")
            break
    if idea["Name"] not in idea_name:
        raise ValueError(f"Idea {idea_name} not found")
    fnames = [exp_file, writeup_file, notes]
    io = InputOutput(yes=True, chat_history_file=f"{folder_name}/{idea_name}_aider.txt")
    if args.model == "deepseek-coder-v2-0724":
        main_model = Model("deepseek/deepseek-coder")
    elif args.model == "llama3.1-405b":
        main_model = Model("openrouter/meta-llama/llama-3.1-405b-instruct")
    else:
        main_model = Model(model)
    coder = Coder.create(
        main_model=main_model,
        fnames=fnames,
        io=io,
        stream=False,
        use_git=False,
        edit_format="diff",
    )
    if args.no_writing:
        generate_latex(coder, args.folder, f"{args.folder}/test.pdf")
    else:
        try:
            perform_writeup(idea, folder_name, coder, client, client_model, engine=args.engine)
        except Exception as e:
            print(f"Failed to perform writeup: {e}")
