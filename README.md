# What a synthetic user population can be trusted to report

Understudy sends synthetic personas through a web app and turns their sessions into findings. I seeded 5 known defects into Sidestreet's web app at controlled doses and reran every hit under 3 resampled populations, to decide which findings the product can act on.

The write-up, with the results, the decisions they fed and the limits, is on the research page: https://minihm.com/studies/understudy-detection/

## Pre-registration

The study was pre-registered at commit 0cc3924 on 2026-10-06 (UTC) in the private development repository, which is available on request. freeze/ is included byte for byte: every file the freeze commit holds there matches it exactly, and each frozen item matches the sha256 that freeze/MANIFEST.json records. freeze/MANIFEST.json is the manifest as frozen; freeze/MANIFEST_AMENDED.json is the same file with the fields the freeze spec prescribes after the freeze (the freeze commit's hash and time, the remote) and the records appended since (amendments, baseline seals, the repository rename). The analysis code locked in freeze/analysis_code.lock.json is included unedited, so its hashes hold too.

2 dated amendments follow, in freeze/amendments/, each with its own sha256 file:

- 2026-10-06, amendment 1: the fixes from the cold dry reads of specs 09 and 10, made before module 7, superseding the lock entries for analysis/detect.py and analysis/check_done_criteria.py.
- 2026-10-09, amendment 2: module 8 drops the 3 resampling arms of entry_removal_saved_partial, whose survival is undefined because its only expected finding is unlocalized; no module 8 data existed.

The files the freeze and its amendments fix by hash are published unedited, local paths included; elsewhere, local paths are written relative to this repository or as `<engine>`, and the venues in 2 probe and design files carry stable pseudonyms (Venue A, Venue B, and so on), which change no figure. Simulapp was Understudy's working name, and Travel Intel was Sidestreet's. Files here refer in places to internal planning and session files, which point at documents not included here.

## Check it yourself

Every figure in report/study.md and report/article.md is recomputed from the committed files, and both documents, with the figure captions, are checked to be exactly their templates rendered from results/figure_registry.json. It needs Python 3 and a clone of sidestreet-ablation-study at d9cba83, whose files the article quotes, and writes nothing:

```
git clone https://github.com/minihm/sidestreet-ablation-study ../sidestreet-ablation-study
git -C ../sidestreet-ablation-study checkout d9cba83
python3 -B analysis/verify_report_figures.py --sidestreet ../sidestreet-ablation-study
```

The commit times the figures read are in results/commit_record.json and the run log's fields they read are in results/run_log_extract.json, both copied from the private development repositories. The probes, the injection harness and the runs need the private engine and Sidestreet's web app, which are not published; specs/ describes each step.

## License

The code (the Python scripts) is under the MIT License, in LICENSE. The data, figures and documents (results/, report/, freeze/, design/, probes/, docs/, specs/) are under CC BY 4.0, in LICENSE-DATA.
