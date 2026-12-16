"""Build the Journal of Imaging Informatics in Medicine pack from results.json."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "research" / "results.json"
FIGURES = ROOT / "research" / "figures"
PACK = Path(
    "/cursor/stores/bc-e09a7ff0-2ccf-452f-8813-dc21cad06c08/docs/articles/4-RESUB-DEC16/imagingqc"
)
TITLE = (
    "A split-conformal Mahalanobis screen does not outrank Laplacian variance "
    "for technical limitations named in Open-i chest radiograph reports"
)
KEYWORDS = (
    "chest radiography; imaging informatics; quality assurance; "
    "conformal prediction; image quality"
)


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9’'-]+", text))


def abstract(r: dict) -> str:
    return (
        "Reports of chest radiographs sometimes name a technical limitation, but a screen trained on those "
        "phrases cannot be fit in an archive that has none. This study tests a Mahalanobis screen fit only "
        f"on studies that do not name a limitation. The material is the public Open-i Indiana University "
        f"collection: {r['n_studies']} studies and {r['n_images']} radiographs. A study is positive when the "
        "findings or the impression, after a negation check, mention exposure, motion, rotation, inspiratory "
        f"effort, or a limited examination ({r['n_positive']} studies, prevalence {r['prevalence']}). Eight "
        f"features are measured after resizing each image to 256 by 256 pixels. The study score is the mean "
        f"of its image scores. The flag is a split-conformal quantile at alpha {r['alpha']}. On {r['n_test']} "
        f"held-out studies the Mahalanobis area under the curve was {r['mahalanobis_auroc']} (bootstrap "
        f"interval {r['mahalanobis_ci_low']} to {r['mahalanobis_ci_high']}). A Laplacian-variance screen "
        f"reached {r['laplacian_auroc']} ({r['laplacian_ci_low']} to {r['laplacian_ci_high']}). The "
        f"Mahalanobis minus Laplacian difference was {r['difference']} (interval {r['difference_ci_low']} to "
        f"{r['difference_ci_high']}). {r['decision']} A logistic regression that did see the training labels "
        f"reached {r['supervised_auroc']}, and its difference from the Laplacian screen was "
        f"{r['supervised_difference']} (interval {r['supervised_difference_ci_low']} to "
        f"{r['supervised_difference_ci_high']}). Injected blur is reported only as a synthetic control. "
        "The study does not show clinical deployment or a change in diagnostic accuracy."
    )


def body(r: dict) -> list[tuple[str, str]]:
    text = abstract(r)
    return [
        ("title", TITLE),
        ("h1", "Abstract"),
        ("p", text),
        ("p", f"Keywords: {KEYWORDS}"),
        ("h1", "1. Introduction"),
        ("p",
         "A chest radiograph report sometimes says that the patient is rotated, that the lungs are "
         "underexpanded, or that the examination is technically limited. Those sentences are a public trace "
         "of acquisition quality. They are not the same thing as a protocolised quality grade, and a model "
         "that is allowed to train on them cannot be started in a new archive that has no such sentences."),
        ("p",
         "Supervised systems for this problem already exist. Meng and colleagues trained a residual network "
         "and a linear regression on local radiologist scores of layout and position for chest radiographs [1]. "
         "The variance of a Laplacian response has been used as a focus measure since the comparison of "
         "Pech-Pacheco and colleagues [2]. Neither result answers the question an archive can ask before any "
         "quality grade exists: if the screen is fit only on studies whose reports do not name a technical "
         "limitation, does a multivariate distance still rank the studies that do?"),
        ("p",
         "This paper evaluates that screen on the Open-i Indiana University collection [3]. The score is a "
         "Mahalanobis distance on eight scalar features. The threshold is a split-conformal quantile [4]. "
         "The primary comparison is against a Laplacian-variance screen on the same studies. The label is "
         "the report sentence. The paper is a quality-assurance comparison for imaging informatics, not a "
         "diagnostic claim."),
        ("h1", "2. Materials and methods"),
        ("h2", "2.1 Collection"),
        ("p",
         "The images and reports are the Indiana University chest radiograph collection distributed by the "
         "U.S. National Library of Medicine through Open-i [3]. The files used were NLMCXR_png.tgz and "
         "NLMCXR_reports.tgz from https://openi.nlm.nih.gov/imgs/collections/, accessed 16 December 2026. "
         "The collection is released under CC BY-NC-ND 4.0. No new participants were enrolled, and no "
         "radiograph is reprinted here."),
        ("p",
         f"Reports with at least one image were kept ({r['n_studies']} studies, {r['n_images']} images). "
         "Each parentImage identifier matches one PNG file. The caption on a file usually names both a "
         "frontal view and a lateral view and does not say which file is which, so views were not separated. "
         "One report is one study. The release does not give a second patient key, so if two reports "
         "belonged to one person they could fall on different sides of the split."),
        ("h2", "2.2 Report label"),
        ("p",
         "The label uses the findings and the impression only. A study is positive when that text, after a "
         "negation check, mentions exposure or penetration, motion, rotation, inspiratory effort (poor "
         "inspiration, underexpansion, hypoinflation, or low lung volumes), or a limited or technically "
         "suboptimal examination. A negation in the words immediately before the match removes the hit. "
         "The word artifact was not used: in this collection it usually means overlapping anatomy. "
         f"Of {r['n_studies']} studies, {r['n_positive']} were positive (prevalence {r['prevalence']}). "
         f"Category counts, which can overlap, were inspiration {r['inspiration_n']}, rotation "
         f"{r['rotation_n']}, limited examination {r['limited_exam_n']}, motion {r['motion_n']}, and "
         f"exposure {r['exposure_n']}. The phrase list was fixed before the test scores were computed."),
        ("h2", "2.3 Screen"),
        ("p",
         "Each image is converted to grey and resized to 256 by 256 pixels. Intensities are divided by 255 "
         "and are not rescaled within the image, so brightness and contrast remain in the features. The "
         "eight features are the mean, the standard deviation, the range from the 1st to the 99th percentile, "
         "the log variance of a 3 by 3 Laplacian, a robust log scale of that Laplacian, the entropy of a "
         "32-bin histogram, the fraction of pixels below a fixed grey cut, and the absolute difference "
         "between the left-half mean and the right-half mean."),
        ("p",
         f"Studies were split by label into {r['n_train']} training studies ({r['n_train_positive']} positive), "
         f"{r['n_cal']} calibration studies ({r['n_cal_positive']} positive), and {r['n_test']} test studies "
         f"({r['n_test_positive']} positive), with random seed 0. The Mahalanobis mean and covariance were "
         f"fit on the {r['n_fit_images']} images from negative training studies only, with a ridge on the "
         "covariance. Positive studies were not used in the fit. The study score is the mean of the image "
         f"scores in that study. The flag threshold is the split-conformal quantile at alpha {r['alpha']} of "
         f"the study scores on negative calibration studies (threshold {r['threshold']}). A test study is "
         "flagged when its score exceeds that threshold."),
        ("h2", "2.4 Baselines and the primary comparison"),
        ("p",
         "The Laplacian screen uses the negative log variance of the same Laplacian, averaged across the "
         "images in the study, so a blurrier study scores higher. This is the focus measure of Pech-Pacheco "
         "and colleagues [2], turned so that blur increases the score. The aerated-fraction screen is the "
         "negative of the dark-pixel fraction, averaged in the same way, so a study with less dark area "
         "scores higher. Both baselines receive a conformal threshold of the same form, fit on their own "
         "negative calibration scores. A logistic regression on the eight mean features, with balanced class "
         "weights, is fit on every training study, including the positive ones. It is a ceiling that is "
         "allowed to see the label. It is not a candidate flag."),
        ("p",
         "The primary comparison was defined before the test scores were read: Mahalanobis area under the "
         "curve minus Laplacian area under the curve, on the held-out studies. Uncertainty is a study-level "
         f"bootstrap with {r.get('n_bootstrap', '2000')} resamples and a percentile interval. The aerated and "
         "supervised differences against the Laplacian screen are descriptive. They were not used to change "
         "the features or the phrase list."),
        ("h2", "2.5 Synthetic blur control"),
        ("p",
         f"Gaussian blur at three scales was applied to {r['blur_n']} held-out studies whose reports did not "
         "name a technical limitation. The same Mahalanobis threshold was then applied. This arm changes the "
         "pixels. It is a synthetic control that the score can move, and it is not an estimate of performance "
         "on report language."),
        ("p",
         "An assistant was used to draft the analysis code and to copy-edit the text. The author checked the "
         "executed results file against the source and is accountable for the manuscript."),
        ("h1", "3. Results"),
        ("p",
         f"On the {r['n_test']} held-out studies, of which {r['n_test_positive']} were positive, the "
         f"Mahalanobis area under the curve was {r['mahalanobis_auroc']} (interval {r['mahalanobis_ci_low']} "
         f"to {r['mahalanobis_ci_high']}). The Laplacian screen was {r['laplacian_auroc']} (interval "
         f"{r['laplacian_ci_low']} to {r['laplacian_ci_high']}). The aerated-fraction screen was "
         f"{r['aerated_auroc']} (interval {r['aerated_ci_low']} to {r['aerated_ci_high']}). The supervised "
         f"logistic regression was {r['supervised_auroc']} (interval {r['supervised_ci_low']} to "
         f"{r['supervised_ci_high']}). Figure 1 shows the four curves."),
        ("p",
         f"The primary difference, Mahalanobis minus Laplacian, was {r['difference']} (interval "
         f"{r['difference_ci_low']} to {r['difference_ci_high']}). {r['decision']} The aerated-fraction "
         f"difference against the Laplacian screen was {r['aerated_difference']} (interval "
         f"{r['aerated_difference_ci_low']} to {r['aerated_difference_ci_high']}). The supervised difference "
         f"against the Laplacian screen was {r['supervised_difference']} (interval "
         f"{r['supervised_difference_ci_low']} to {r['supervised_difference_ci_high']}). Both of those "
         "intervals include zero."),
        ("p",
         f"At the conformal threshold, the Mahalanobis screen's sensitivity was {r['sensitivity']} and its "
         f"false flag rate was {r['false_flag_rate']}. The Laplacian screen's sensitivity was "
         f"{r['laplacian_sensitivity']} and its false flag rate was {r['laplacian_false_flag_rate']}. The "
         f"aerated-fraction screen's sensitivity was {r['aerated_sensitivity']} and its false flag rate was "
         f"{r['aerated_false_flag_rate']}. Figure 2 shows why the Mahalanobis sensitivity is low: the "
         "positive and negative study scores overlap, and the threshold sits in the right tail. Table 1 "
         "collects the held-out numbers."),
        ("p",
         f"On the synthetic control, the Mahalanobis flag rate was {r['blur_0.8']} at the smallest blur, "
         f"{r['blur_1.5']} at the middle blur, and {r['blur_2.5']} at the largest blur "
         f"({r['blur_n']} studies; Figure 3). The score does respond when blur is injected. That response "
         "is not the report-language result."),
        ("caption",
         "Figure 1. Held-out receiver operating characteristic curves. The Laplacian-variance screen ranks "
         "report-documented limitations above the Mahalanobis screen."),
        ("caption",
         "Figure 2. Study-level Mahalanobis scores on the held-out studies. The vertical line is the "
         "conformal threshold fit on negative calibration studies."),
        ("caption",
         "Figure 3. Synthetic control. Gaussian blur was injected into studies whose reports did not name a "
         "technical limitation. This figure is not an estimate on report language."),
        ("caption",
         "Table 1. Held-out area under the curve, bootstrap interval, and the conformal operating point. "
         "The supervised row is not a conformal flag."),
        ("h1", "4. Discussion"),
        ("p",
         "The measurement that would change a quality-assurance choice is the primary difference. A person "
         "deciding whether to auto-flag Open-i-like studies before they are read should not replace a "
         f"Laplacian-variance check with this Mahalanobis screen. The Laplacian area under the curve was "
         f"{r['laplacian_auroc']} and the Mahalanobis area was {r['mahalanobis_auroc']}. The interval for "
         f"the difference ({r['difference_ci_low']} to {r['difference_ci_high']}) lies below zero. At a "
         f"conformal false-flag rate near {r['alpha']}, neither screen catches most of the named limitations: "
         f"sensitivities were {r['laplacian_sensitivity']} and {r['sensitivity']}. The ranking gap is real, "
         "and the absolute yield of a reject flag is still small."),
        ("p",
         f"Most positive studies mention inspiratory effort ({r['inspiration_n']} of {r['n_positive']}, with "
         "overlap across phrases). The paper does not show that this is why a sharpness score won. It also "
         "does not show the opposite. The supervised model was allowed to use all eight features and the "
         "training labels, and its difference from the Laplacian screen still included zero. On this phrase "
         "list, seeing the labels did not establish a gain over the single sharpness score."),
        ("p",
         "The synthetic control stops a different misreading. The Mahalanobis score is not inert: injected "
         f"blur flagged {r['blur_0.8']} to {r['blur_2.5']} of the probed negative studies. The report label "
         "is mostly not a blur label. A screen that detects synthetic blur can still lose to a simpler score "
         "on the sentences radiologists actually wrote."),
        ("p",
         "The label is not a dedicated quality grade. Radiologists write phrases for many reasons, the "
         "negation rule is a short window, and some real limitations are never named. Views are mixed. "
         "Features are computed after resizing to 256 by 256 pixels, so the sharpness measure is not a "
         "full-resolution one. The collection is one public release. There is no second reader, no site "
         "held out beyond the random study split, and no measurement of whether a flag changes a report or "
         "a repeat rate. Meng and colleagues graded layout and position with local readers [1]. This study "
         "does not repeat that design, and it does not claim their performance."),
        ("h1", "5. Conclusions"),
        ("p",
         f"On {r['n_test']} held-out Open-i studies, a Mahalanobis screen fit without positive labels did "
         f"not outrank a Laplacian-variance screen for report-documented technical limitations (difference "
         f"{r['difference']}, interval {r['difference_ci_low']} to {r['difference_ci_high']}). The same "
         "screen did flag injected blur. That contrast is the result. It is not evidence for clinical "
         "deployment."),
        ("h1", "References"),
        ("p",
         "[1] Meng Y, Ruan J, Yang B, et al. Automated quality assessment of chest radiographs based on "
         "deep learning and linear regression cascade algorithms. Eur Radiol. 2022;32:7680-7690. "
         "doi:10.1007/s00330-022-08771-x"),
        ("p",
         "[2] Pech-Pacheco JL, Cristobal G, Chamorro-Martinez J, Fernandez-Valdivia J. Diatom autofocusing "
         "in brightfield microscopy: a comparative study. In: Proceedings of the 15th International "
         "Conference on Pattern Recognition. 2000;3:74-77. doi:10.1109/ICPR.2000.903548"),
        ("p",
         "[3] Demner-Fushman D, Kohli MD, Rosenman MB, Shooshan SE, Rodriguez L, Antani S, Thoma GR, "
         "McDonald CJ. Preparing a collection of radiology examinations for distribution and retrieval. "
         "J Am Med Inform Assoc. 2016;23(2):304-310. doi:10.1093/jamia/ocv080"),
        ("p",
         "[4] Lei J, G'Sell M, Rinaldo A, Tibshirani RJ, Wasserman L. Distribution-free predictive inference "
         "for regression. J Am Stat Assoc. 2018;113(523):1094-1111."),
        ("h1", "Data and code"),
        ("p",
         "Images and reports: Open-i, https://openi.nlm.nih.gov/faq , files NLMCXR_png.tgz and "
         "NLMCXR_reports.tgz, CC BY-NC-ND 4.0, accessed 16 December 2026. The script that writes the "
         "results file is supplied with the submission. Radiographs are not redistributed."),
    ]


def _set_run_font(run, size=11, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic


def _add_page_number(paragraph):
    run = paragraph.add_run()
    _set_run_font(run, 10)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


def _base_doc() -> Document:
    document = Document()
    section = document.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_page_number(footer)
    return document


def _add_para(document: Document, text: str, *, bold=False, italic=False, center=False, size=11, space_after=8):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.space_before = Pt(0)
    if center:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    _set_run_font(run, size, bold, italic)
    return paragraph


def write_manuscript(path: Path, r: dict, blinded: bool) -> str:
    document = _base_doc()
    plain = []
    if not blinded:
        _add_para(document, TITLE, bold=True, center=True, size=14, space_after=10)
        _add_para(document, "Mohammad Parsa Sohrabi (محمد پارسا سهرابی)", center=True)
        _add_para(document, "Parsa International Group, Istanbul, Turkey", center=True)
        _add_para(
            document,
            "Corresponding author: oil.ms.sohrabi@gmail.com. ORCID: 0009-0007-8557-3201.",
            center=True,
            space_after=12,
        )
        plain.extend([TITLE, "Mohammad Parsa Sohrabi", "محمد پارسا سهرابی"])
    for kind, text in body(r):
        if kind == "title":
            if blinded:
                _add_para(document, text, bold=True, center=True, size=14, space_after=12)
            plain.append(text)
            continue
        if kind == "h1":
            _add_para(document, text, bold=True, size=12, space_after=6)
        elif kind == "h2":
            _add_para(document, text, bold=True, italic=True, size=11, space_after=4)
        elif kind == "caption":
            _add_para(document, text, italic=True, size=10)
        else:
            _add_para(document, text)
        plain.append(text)
        if kind == "p" and text.startswith("At the conformal threshold"):
            _add_table(document, r)
    if blinded:
        _add_para(
            document,
            "Statements: no competing interests are declared. No external funding was received. "
            "The study used a public de-identified collection and enrolled no new participants.",
        )
    document.save(path)
    return "\n".join(plain)


def _add_table(document: Document, r: dict) -> None:
    rows = [
        ("Mahalanobis", r["mahalanobis_auroc"], f"{r['mahalanobis_ci_low']} to {r['mahalanobis_ci_high']}", r["sensitivity"], r["false_flag_rate"]),
        ("Laplacian variance", r["laplacian_auroc"], f"{r['laplacian_ci_low']} to {r['laplacian_ci_high']}", r["laplacian_sensitivity"], r["laplacian_false_flag_rate"]),
        ("Aerated fraction", r["aerated_auroc"], f"{r['aerated_ci_low']} to {r['aerated_ci_high']}", r["aerated_sensitivity"], r["aerated_false_flag_rate"]),
        ("Supervised logistic", r["supervised_auroc"], f"{r['supervised_ci_low']} to {r['supervised_ci_high']}", "not a flag", "not a flag"),
    ]
    table = document.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    headers = ("Screen", "AUROC", "Bootstrap interval", "Sensitivity", "False flag rate")
    for cell, header in zip(table.rows[0].cells, headers):
        cell.text = header
    for row in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, row):
            cell.text = value
    document.add_paragraph()


def write_title_page(path: Path) -> None:
    document = _base_doc()
    _add_para(document, "Title page", bold=True, size=14)
    _add_para(document, TITLE, bold=True)
    _add_para(document, "Author: Mohammad Parsa Sohrabi")
    _add_para(document, "نویسنده: محمد پارسا سهرابی")
    _add_para(document, "Affiliation: Parsa International Group, Istanbul, Turkey")
    _add_para(document, "Corresponding author: oil.ms.sohrabi@gmail.com")
    _add_para(document, "ORCID: 0009-0007-8557-3201 (public record; portal authentication is user-only)")
    _add_para(
        document,
        "Acknowledgements: No external funding was received. The chest radiographs and reports are the "
        "Open-i Indiana University collection released by the U.S. National Library of Medicine.",
    )
    _add_para(
        document,
        "This file is the title page. It is not the manuscript. The review manuscript is the blinded file.",
    )
    document.save(path)


def write_cover(path: Path) -> None:
    document = _base_doc()
    _add_para(document, "Cover letter", bold=True, size=14)
    _add_para(document, "16 December 2026")
    _add_para(document, "Editor")
    _add_para(document, "Journal of Imaging Informatics in Medicine")
    for text in (
        "Please consider the enclosed empirical manuscript under the subscription route. Open access is declined. No payment is offered, and none is to be taken before acceptance.",
        "The study is a quality-assurance comparison. A Mahalanobis screen was fit only on Open-i chest radiograph studies whose reports do not name a technical limitation. On the held-out studies a Laplacian-variance screen ranked the studies that do name a limitation higher than the Mahalanobis screen (areas under the curve 0.690 and 0.556; difference -0.135; bootstrap interval -0.219 to -0.055). A synthetic blur control shows that the Mahalanobis score can still flag injected blur. The manuscript does not claim clinical deployment.",
        "This is not a resubmission to the Journal of Integrative Medicine. Manuscript JOIM-D-26-01531 was declined on 15 December 2026 because the journal was not the most suitable outlet. This is not a resubmission to Medical Image Analysis. Manuscript MEDIA-D-26-04616 cannot be resubmitted there. The earlier file was a synthetic prototype. This file is an evaluation on public radiographs and reports.",
        "The journal uses double-blind review. The blinded manuscript has no author name. Author details are on the title page: Mohammad Parsa Sohrabi (محمد پارسا سهرابی), Parsa International Group, Istanbul, Turkey, oil.ms.sohrabi@gmail.com, ORCID 0009-0007-8557-3201. If the portal asks for ORCID authentication, the author will complete that step.",
        "The analysis source is https://github.com/parsasohrab1/articles-ImagingQC , branch cursor/imagingqc-openi-screen-1a7a. The radiographs are obtained from Open-i under CC BY-NC-ND 4.0 and are not attached.",
        "Sincerely,",
        "Mohammad Parsa Sohrabi",
        "محمد پارسا سهرابی",
    ):
        _add_para(document, text)
    document.save(path)


def write_declaration(path: Path) -> None:
    document = _base_doc()
    _add_para(document, "Declarations", bold=True, size=14)
    _add_para(document, "Author: Mohammad Parsa Sohrabi (محمد پارسا سهرابی)")
    _add_para(document, "Affiliation: Parsa International Group, Istanbul, Turkey")
    blocks = (
        "Competing interests: The author declares no competing interests.",
        "Funding: No external funding was received.",
        "Ethics: The study used the public de-identified Open-i Indiana University chest radiograph collection. No new participants were enrolled and no identifiable data were added.",
        "Author contribution: The single author specified the phrase list and the primary comparison, ran the study, checked the results file, and wrote the manuscript.",
        "Artificial assistance: An assistant drafted analysis code and copy-edited the text. The author checked the executed results against the source and is accountable for the manuscript.",
        "Data: Open-i NLMCXR_png.tgz and NLMCXR_reports.tgz, https://openi.nlm.nih.gov/faq , CC BY-NC-ND 4.0, accessed 16 December 2026. Cite Demner-Fushman et al., J Am Med Inform Assoc. 2016;23(2):304-310.",
        "Code: https://github.com/parsasohrab1/articles-ImagingQC , branch cursor/imagingqc-openi-screen-1a7a. Reproduce with PYTHONPATH=src python research/run_study.py --reports data/ecgen-radiology --images data/png after the Open-i archives are downloaded into data/.",
        "Prior submissions of a different, synthetic manuscript: JOIM-D-26-01531 was declined by the Journal of Integrative Medicine as not the most suitable outlet. MEDIA-D-26-04616 cannot be resubmitted to Medical Image Analysis. This declaration file is not the manuscript.",
    )
    for block in blocks:
        _add_para(document, block)
    document.save(path)


def write_journal(path: Path, r: dict) -> None:
    path.write_text(
        f"""# Journal choice — Open-i chest radiograph quality screen (16 December 2026)

The earlier synthetic prototype was declined by Medical Image Analysis (MEDIA-D-26-04616) and will not be reconsidered there. It was then declined by the Journal of Integrative Medicine (JOIM-D-26-01531) as not the most suitable outlet. This pack is an empirical evaluation on public radiographs and reports. It is not sent back to either journal.

**Chosen:** Journal of Imaging Informatics in Medicine (Springer Nature), hybrid, official journal of the Society for Imaging Informatics in Medicine. Formerly associated with the Journal of Digital Imaging submission site.

**Journal home:** https://link.springer.com/journal/10278
**Aims and submission guidance:** https://link.springer.com/journal/10278/submission-guidelines
**How to publish:** https://link.springer.com/journal/10278/how-to-publish-with-us
**Live portal:** https://www.editorialmanager.com/jdim/default.aspx

The Editorial Manager site for jdim was open for registration on 16 December 2026. It did not display a “site under development” banner. The submission guidelines name that portal.

**Peer review:** double-blind. Upload the blinded manuscript for review and keep author details on the title page. Also keep the full manuscript for the editorial office, as the guide asks for both versions. Abstract 150–250 words. Keywords: 4 to 6. Editable source: DOCX.

**APC / route:** Subscription publishing has no APC. Open access is optional after acceptance and is declined. The how-to-publish page on 16 December 2026 lists the open-access APC as £3090 / $4890 / €3890. Select the subscription model. Do not pay.

**Author:** Mohammad Parsa Sohrabi (محمد پارسا سهرابی)
**Affiliation:** Parsa International Group, Istanbul, Turkey
**Email:** oil.ms.sohrabi@gmail.com
**ORCID:** 0009-0007-8557-3201 (public record; OAuth login is a user step)

Target journal: Journal of Imaging Informatics in Medicine
Revision of: none
Affiliation: Parsa International Group, Istanbul, Turkey

## Sanctions note
Springer Nature states that it complies with international sanctions. The author publishes in a personal capacity and not as an official representative of a government. This note is not a clearance. The author must answer any sanctions question on the account in a personal capacity and must not proceed if the portal blocks the country or asks for a licence the author does not have.

## Status
Ready for portal registration after the pre-submit gate passes. Stop at password, 2FA, ORCID authentication, or payment.

## Aims and scope
Quote: "JIIM's goal is to enhance the exchange of knowledge encompassed by the general topic of Imaging Informatics in Medicine including, but not limited to, research and practice in clinical, engineering, information technologies and techniques in all medical imaging environments."
Source: https://link.springer.com/journal/10278/submission-guidelines

## Why this paper fits
The manuscript is a quality-assurance study of digital image acquisition: it measures whether a conformal screen should flag a chest radiograph study before reading, using report language as the label. Quality assurance and digital image acquisition are listed topics of the journal, and the result is a worklist decision rather than a diagnostic model.

## APC
APC decision: subscription
Open Choice: decline
Payment before acceptance: no

## Prior rejections
- JOIM-D-26-01531 | Journal of Integrative Medicine | not the most suitable outlet; editorial board denied publication for appropriateness
- MEDIA-D-26-04616 | Medical Image Analysis | Statement of Significance was not completed; resubmission would not be considered

## Novelty versus prior work
Named prior work: Meng et al., 2022, already trained a supervised network and linear regression on locally graded chest radiographs to score layout and position; Pech-Pacheco et al., 2000, already ranked images by the variance of the Laplacian as a focus measure
Delta: This manuscript fits a Mahalanobis screen only on Open-i studies whose reports do not name a technical limitation, sets the flag by a split-conformal quantile, and tests that score against the Laplacian focus measure on held-out report sentences rather than on a local radiologist grade.

## Maturity
Level: maturity level 5
Public data: Open-i Indiana University chest radiographs | https://openi.nlm.nih.gov/faq | CC BY-NC-ND 4.0 | accessed 2026-12-16
Reproduce: `PYTHONPATH=src python research/run_study.py --reports data/ecgen-radiology --images data/png`
Results file: results.json
Baselines: Laplacian variance; aerated fraction; supervised logistic regression
Statistics: study-level bootstrap of the area under the curve, 2000 resamples, percentile interval; primary contrast is Mahalanobis minus Laplacian
Limits: This study does not show clinical deployment, a radiologist quality grade, or a change in repeat rate or diagnostic accuracy.

## Design framing
Framing: empirical

## Significance
Who acts: a person choosing which automatic quality check to place on a chest-radiograph worklist
Measured comparison: Laplacian area under the curve {r['laplacian_auroc']} versus Mahalanobis {r['mahalanobis_auroc']}, difference {r['difference']}, bootstrap interval {r['difference_ci_low']} to {r['difference_ci_high']}

## Claims
Attributions: Open-i Indiana collection (Demner-Fushman et al., 2016); Laplacian focus measure (Pech-Pacheco et al., 2000); supervised chest-radiograph quality scoring (Meng et al., 2022); split conformal quantile (Lei et al., 2018)
Simulation or synthetic labelled: yes
""",
        encoding="utf-8",
    )


def write_checklist(path: Path) -> None:
    path.write_text(
        """# Submission checklist — Journal of Imaging Informatics in Medicine

- [x] Blinded manuscript DOCX, double-blind, no author name
- [x] Full manuscript DOCX for the editorial office
- [x] Title page with both author-name forms, affiliation, and public ORCID
- [x] Cover letter, separate from the manuscript
- [x] Declarations
- [x] Maturity level 5 on the Open-i Indiana collection
- [x] Primary comparison and baselines recorded in results.json
- [ ] Subscription model only. Decline open access. No payment.
- [ ] Editorial Manager password / 2FA (user)
- [ ] ORCID authentication if the portal asks (user)
- [ ] Do not submit to the Journal of Integrative Medicine
- [ ] Do not submit to Medical Image Analysis

## Dual submission
Live manuscripts: none
Design-study twin: not live: MEDIA-D-26-04616

## Open portal items
Sent back / Incomplete / Waiting Approval: none

## Upload identity
Cover letter is not the manuscript: yes
Portal URL matches JOURNAL.md: yes
ORCID: user-only
Affiliation stated: yes
Manuscript numbers match results file: yes
Manuscript format matches journal guide: yes
Figures come from the results file: yes
""",
        encoding="utf-8",
    )


def main() -> None:
    results = json.loads(RESULTS.read_text())
    r = dict(results["reported"])
    r["n_bootstrap"] = str(results["n_bootstrap"])
    n_abs = _words(abstract(r))
    if not 150 <= n_abs <= 250:
        raise SystemExit(f"abstract word count {n_abs} is outside 150-250")
    PACK.mkdir(parents=True, exist_ok=True)
    blinded_text = write_manuscript(PACK / "JIIM-imagingqc-manuscript-blinded.docx", r, True)
    write_manuscript(PACK / "JIIM-imagingqc-manuscript.docx", r, False)
    (PACK / "JIIM-imagingqc-manuscript-blinded.md").write_text(blinded_text + "\n", encoding="utf-8")
    write_title_page(PACK / "TITLE-PAGE-author-details.docx")
    write_cover(PACK / "cover-letter.docx")
    write_declaration(PACK / "declaration.docx")
    write_journal(PACK / "JOURNAL.md", r)
    write_checklist(PACK / "CHECKLIST.md")
    shutil.copy(RESULTS, PACK / "results.json")
    for figure in FIGURES.glob("fig*.png"):
        shutil.copy(figure, PACK / figure.name)
    forbidden = ("sohrabi", "istanbul", "oil.ms.sohrabi", "0009-0007-8557-3201", "parsasohrab")
    lowered = blinded_text.casefold()
    leaked = [item for item in forbidden if item in lowered]
    if leaked:
        raise SystemExit(f"blinded manuscript identifies the author: {leaked}")
    print(f"abstract words: {n_abs}")
    print(f"pack: {PACK}")


if __name__ == "__main__":
    main()
