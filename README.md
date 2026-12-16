# articles-ImagingQC

Study-level screen for technical limitations named in public chest-radiograph reports.

The screen is a Mahalanobis score on eight image features. It is fit only on images from Open-i Indiana studies whose findings and impression do not mention a technical limitation. The flag is a split-conformal quantile (alpha 0.05) of the mean score in a study. Report language is the evaluation label. A Laplacian-variance screen and an aerated-fraction screen are the baselines. A logistic regression that does see the training labels is reported as a ceiling. A Gaussian-blur probe is a synthetic positive control and is labelled as such.

This is an empirical evaluation at maturity level 5 on the public Open-i collection. It does not show clinical use, a radiologist quality grade, or a change in diagnostic accuracy.

## Reproduce

```sh
sh research/download_openi.sh data
pip install -e ".[study,dev]"
PYTHONPATH=src python research/run_study.py --reports data/ecgen-radiology --images data/png
pytest
```

The radiographs are CC BY-NC-ND 4.0 and are not committed. Cite Demner-Fushman et al., J Am Med Inform Assoc. 2016;23(2):304-310, and the U.S. National Library of Medicine.

## Author

Mohammad Parsa Sohrabi (محمد پارسا سهرابی), Parsa International Group, Istanbul, Turkey. oil.ms.sohrabi@gmail.com
