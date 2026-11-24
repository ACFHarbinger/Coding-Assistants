# Topic 2 (`anime-stitcher-extractor`) - Round 2 research: Claude, Q13 (shippable reimplementations and alternatives for the tools we cannot ship)

Date: 2026-11-24. Status: research notes, advisory, **not legal advice**. Nothing here is a repo rule. Research only: pages read with `curl`/web fetch/web search and Google Patents' public JSON search endpoint; nothing downloaded into the repo, installed or run. Protected filter files and AGENTS.md were not touched and no deny list is quoted.

Inputs read first: `owner-decisions.md` (all addenda incl. the OpenPose USD 25,000 quote and the Q12 addendum), `round-2-research-claude-q12.md` section 11 (licence table), `round-2-research-claude-q10.md`, `round-2-research-claude-q11.md` (licence verdicts), `round-1-plan.md` (claim format).

Labelling rule: **Claim N** entries are sourced (URL, title, date, a quote or figure of at most two sentences read on that page, confidence, evidence level, licence status and commercial-use implication). Anything labelled **Claude design inference** is my own reasoning. "Read" means I opened the text on 2026-11-24. Where a page could not be opened, I say so.

---

## 1. Summary

1. **The owner's two examples fail as stated.** (a) "AMD Vitis-AI libdpopenpose": I found no repository or file called `libdpopenpose`. What exists is the Vitis AI Library's `vitis::ai::OpenPose` wrapper and a Caffe model `openpose_pruned_0_3` in the Vitis-AI model zoo. The repo is Apache-2.0, but the model weights are a separate download whose origin (trained from scratch or converted from CMU's weights) is **not stated anywhere I could read**; the model is also built for Xilinx/AMD DPU hardware, not a PC. Verdict: **unclear**, do not rely on it. (b) ControlNet: the repo is Apache-2.0, but its `annotator/openpose/` folder carries CMU's own non-commercial licence file, and the body weights used by the preprocessor are a converted copy of CMU's caffemodel (per the converter's README). The Hugging Face weights repo is tagged `openrail`, which cannot relicense CMU's material. Verdict: **research only**.
2. **The owner's "clean reimplementation" thesis is half right.** Copyright and contract terms on code and weights are real, so code written from a paper with our own weights is not bound by CMU's licence. But three separate things survive a clean reimplementation: **patents** (not covered by copyright; one relevant live family found, see section 7), **training-data terms** (COCO images are Flickr-governed; several other pose sets unread), and **the pretraining chain** of the backbone (ImageNet-style weights). So "shippable" depends on the weights' whole chain, not on the code licence.
3. **Genuinely shippable candidates** (on the paper trail I could read): RTMPose/RTMO via MMPose (Apache code; weights conditions pending a data read), DWPose weights (Apache-2.0 tag, trained on COCO-WholeBody + UBody, **not** derived from OpenPose), ViTPose (Apache-2.0), TAPNet/TAPIR weights (Apache-2.0 stated in the README, but a patent family exists), XFeat, DISK and LightGlue (Apache code and weights, without SuperPoint), BiRefNet and ToonOut (MIT), SAM 2.1 (Apache-2.0), OpenCV Lucas-Kanade and scikit-image/kornia/piq/torchmetrics code (permissive, learned weights separate).
4. **Not shippable** (read): OpenPose and every weight converted from it, CoTracker, SuperPoint, RMBG, MatAnyone, Q-Align (S-Lab), pyiqa, Ultralytics YOLO-pose (AGPL-3.0 unless a commercial licence is bought, not read).
5. **Patents:** I found **no** patent or application on OpenPose/Part Affinity Fields assigned to CMU, none on RTMPose, none on masked phase correlation, none on DINO; I did find a **granted EP patent and pending US application** by Google DeepMind's successor entity titled "Tracking query points in videos using neural networks", with inventors who match the TAPIR authors. Apache-2.0 section 3 grants a patent licence only for the official code; a clean reimplementation of TAPIR would not get it. Search coverage is limited (section 7).

---

## 2. Owner's two examples, tested

- **Claim 1 - CMU's OpenPose licence is per-copy and extends to derivatives you make; it does not mention weights or patents.**
  - Source: https://raw.githubusercontent.com/CMU-Perceptual-Computing-Lab/openpose/master/LICENSE | "OPENPOSE: MULTIPERSON KEYPOINT DETECTION SOFTWARE LICENSE AGREEMENT" | read 2026-11-24 | "the term 'Software' means (i) the actual copy of all or any portion of code for program routines made accessible to Licensee by Licensor ... and (ii) all or any derivatives and/or modifications created or made by You to any of the items specified in (i)." The DERIVATIVES clause says derivatives "will be owned by Licensor" and may be used only "for your own noncommercial internal research purposes".
  - Confidence high. Evidence: licence text. A text search of the licence finds the words "patent" 0 times and "weights" 0 times.
  - Licence status: non-commercial research only; commercial route is the separate CMU/FlintBox agreement the owner quoted (not read by me). Implication: the definition of Software is about code copies handed to the licensee and modifications of them. It says nothing about a model trained by someone else from scratch. It also says nothing about converted weights, so the converted-weights question is **open**, not answered either way (Claude design inference: assume the risk is real, since the weights were distributed by CMU under the same repo).
- **Claim 2 - The Vitis-AI repo is Apache-2.0, but I found no `libdpopenpose`.**
  - Source: https://api.github.com/repos/Xilinx/Vitis-AI (licence field) and https://raw.githubusercontent.com/Xilinx/Vitis-AI/master/LICENSE | read 2026-11-24 | API: `"spdx_id": "Apache-2.0"`; LICENSE header "Apache License Version 2.0, January 2004". A full recursive tree listing of the `master` branch (https://api.github.com/repos/Xilinx/Vitis-AI/git/trees/master?recursive=1) contains the string "dpopenpose" 0 times.
  - Confidence high (licence), medium (absence; the tree is of the current default branch only). Licence: code Apache-2.0, commercial use allowed with notices. Implication: the name in the owner's claim does not match anything I could find; AMD docs call the component `vitis::ai::OpenPose` (below).
- **Claim 3 - AMD's own documentation lists the OpenPose model as a Caffe model `openpose_pruned_0_3`.**
  - Source: https://docs.amd.com/r/en-US/ug1354-xilinx-ai-sdk/Openpose-Detection | "Openpose Detection - UG1354" | read 2026-11-24 | the page lists the model "openpose_pruned_0_3" with framework "Caffe". The page says nothing on training data, licence or CMU.
  - Confidence high. Evidence: vendor documentation. Licence: none stated on that page.
- **Claim 4 - The zoo row says trained on AI Challenger; the pre-training origin is not stated; the zoo is Apache-2.0 but a separate AMD non-commercial licence exists for other models.**
  - Source: https://raw.githubusercontent.com/Xilinx/Vitis-AI/v1.4/models/AI-Model-Zoo/README.md | "Vitis AI Model Zoo" (v1.4) | read 2026-11-24 | table row 20: "Pose Estimation | cf_openpose_aichallenger_368_368_0.3_189.7G_1.4 | caffe | 368*368 | 189.7G | ai_challenger"; and "Xilinx AI Model Zoo is licensed under Apache License Version 2.0". The model's own `model.yaml` (same branch) says "Openpose - Multiple person Pose Estimation", framework caffe, with the weights as an external `xilinx.com/bin/public/openDownload` zip.
  - Companion: https://raw.githubusercontent.com/Xilinx/Vitis-AI/master/model_zoo/AMD-license-agreement-for-non-commercial-models.md | read | "AMD grants you a license to use, modify, and distribute the Trained Models solely for non-commercial and research purposes." The model list in that file names classification networks (inception, resnet, vgg, mobilenet, efficientnet, ViT, OFA ...); a text search finds no OpenPose entry.
  - Confidence high on what is stated; the weights themselves were **not** opened (a zip download, outside what I may do). Not found: whether AMD initialised from CMU's caffemodel or trained on AI Challenger from scratch, and the AI Challenger dataset's terms. Verdict: **unclear**. Even if the code and zoo are Apache-2.0, the weights' lineage is undocumented, and the xmodel format targets DPU hardware (Claude design inference: not usable in our PC pipeline in any case).
- **Claim 5 - ControlNet's code licence is Apache-2.0, but its OpenPose annotator folder is CMU-licensed.**
  - Source: https://raw.githubusercontent.com/lllyasviel/ControlNet/main/LICENSE (header "Apache License Version 2.0") and https://raw.githubusercontent.com/lllyasviel/ControlNet/main/annotator/openpose/LICENSE | read 2026-11-24 | the second file opens "OPENPOSE: MULTIPERSON KEYPOINT DETECTION SOFTWARE LICENSE AGREEMENT ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY" (the same text as Claim 1). `annotator/openpose/__init__.py` begins "# Original from CMU ... # 2nd Edited by https://github.com/Hzzone/pytorch-openpose # 3rd Edited by ControlNet".
  - Confidence high. Licence: Apache-2.0 for the repo as a whole, CMU's licence for the folder it ships, so the folder inherits the non-commercial restriction by its own licence file. Implication: the owner's "Apache" reading holds for the other annotators, not for the pose one.
- **Claim 6 - The preprocessor's body weights are a conversion of CMU's caffemodel.**
  - Source: https://raw.githubusercontent.com/Hzzone/pytorch-openpose/master/README.md | "pytorch-openpose" | read 2026-11-24 | "the pytorch model is directly converted from openpose caffemodel by caffemodel2pytorch." ControlNet's `__init__.py` downloads `body_pose_model.pth` from `huggingface.co/lllyasviel/ControlNet/.../annotator/ckpts/`, and the HF API lists that file as `annotator/ckpts/body_pose_model.pth`. The Hzzone repo's GitHub licence field is `null` (API read), so it grants nothing by itself.
  - Confidence high on the chain (README sentence plus the file name match); medium that the ControlNet file is byte-identical to the Hzzone file (not compared). Evidence: README, API. Licence: weights inherit CMU's terms (Claude design inference; the CMU text defines "Software" by code and derivatives, see Claim 1, so a court's view on weights is unknown). Verdict: **research only**.
- **Claim 7 - The Hugging Face tags on the weights repos do not cure that: `openrail` and `other`.**
  - Source: https://huggingface.co/api/models/lllyasviel/ControlNet and https://huggingface.co/api/models/lllyasviel/Annotators | read 2026-11-24 | ControlNet card front matter: "license: openrail" (not "creativeml-openrail-m"); Annotators: tag `license:other`, README front matter "license: other". Both list pose checkpoints.
  - Confidence high. Implication: a labeller (not CMU) put the tag. A downstream licensor cannot grant what CMU has not granted (Claude design inference).
- **Claim 8 - CreativeML Open RAIL-M: broad grants, flow-down use restrictions; none names adult content as such.**
  - Source: https://raw.githubusercontent.com/CompVis/stable-diffusion/main/LICENSE | "CreativeML Open RAIL-M dated August 22, 2022" | read 2026-11-24 | para 5: "You cannot use the Model and the Derivatives of the Model for the specified restricted uses ... You shall require all of Your users who use the Model or a Derivative of the Model to comply with the terms of this paragraph." Attachment A lists (paraphrased): law violation, exploiting or harming minors, harmful false information, personal data used to harm, defamation/harassment, fully automated decisions on legal rights, discrimination, exploiting vulnerabilities of groups, medical advice, justice/law enforcement uses.
  - Confidence high. Licence status: commercial use allowed (grants are "royalty-free"; distribution allowed). Implication for a shipped adult game: **no adult-content ban** in Attachment A as read; the live conditions are the minors and law-violation limits and the obligation to pass the restrictions to our users (our end-user terms must carry them if we ship a covered model). It governs the Model, not CMU's pose weights inside the annotator (Claude design inference). Note the HF ControlNet card says only "openrail", so which text applies is itself unclear. Not legal advice.

---

## 3. Pose and keypoints

- **Claim 9 - MMPose (RTMPose, RTMO, DWPose training code) is Apache-2.0; RTMPose weights are trained on COCO and on combined datasets.**
  - Source: https://github.com/open-mmlab/mmpose (README, raw: https://raw.githubusercontent.com/open-mmlab/mmpose/main/README.md) | read 2026-11-24 | "This project is released under the Apache 2.0 license." RTMPose README (projects/rtmpose): "RTMPose-m achieves 75.8% AP on COCO with 90+ FPS on an Intel i7-11700 CPU"; "all models are trained on multi-domain combined datasets" (Body8 family).
  - Confidence high on licence, medium on data: the Body8 constituent datasets and their terms were **not** read. Licence: code Apache-2.0; commercial use allowed. Weights: the README does not carry a separate weights licence (LICENSE read; no weights clause found). Verdict: **shippable with conditions** (read each training dataset's terms, keep notices, confirm weights are covered by the repo licence).
- **Claim 10 - DWPose: Apache-2.0 code and weights tag, distilled from RTMPose-style teachers and trained on COCO-WholeBody + UBody, not from OpenPose; it was built as an OpenPose replacement.**
  - Source: https://raw.githubusercontent.com/IDEA-Research/DWPose/main/README.md | "Effective Whole-body Pose Estimation with Two-stages Distillation" | read 2026-11-24 | "we also replace Openpose with DWPose for ControlNet, obtaining better Generated Images." Repo LICENSE header: "Apache License Version 2.0". HF API `yzd-v/DWPose`: tags `license:apache-2.0`, files are onnx. README says it prepares COCO and UBody for training.
  - Confidence high on licence tags; medium on the full teacher/data chain (the ICCV paper was not read). Licence: code Apache-2.0; weights Apache-2.0 per HF tag; no separate weights text found. Implication: the weights chain does not go through CMU's caffemodel as far as I could read. Remaining: COCO-WholeBody and UBody terms (unread), and the YOLOX detector used alongside. Verdict: **shippable with conditions** (best candidate for an OpenPose replacement; the repo already uses it per Q12).
- **Claim 11 - ViTPose: Apache-2.0 code; Hugging Face weights tagged Apache-2.0; trained on COCO and other human datasets.**
  - Source: https://raw.githubusercontent.com/ViTAE-Transformer/ViTPose/main/LICENSE ("Copyright 2018-2020 Open-MMLab ... Apache License Version 2.0") and https://huggingface.co/api/models/usyd-community/vitpose-base-simple | read 2026-11-24 | tags `license:apache-2.0`, `keypoint-detection`; README: "ViTPose-B | MAE | 256x192 | 75.8" AP on COCO val.
  - Confidence medium: the original repo's weights are on OneDrive with no weights licence text; the HF mirror carries the tag only. Verdict: **shippable with conditions** (confirm which training sets: COCO, MPII, AIC, CrowdPose are mentioned in the paper, not read here).
- **Claim 12 - HRNet (pose) has MIT code and no stated weights licence.**
  - Source: https://raw.githubusercontent.com/leoxiaobin/deep-high-resolution-net.pytorch/master/LICENSE | "MIT License Copyright (c) 2019 Leo Xiao" | read 2026-11-24.
  - Confidence high on code; weights are on external drives, licence not stated. Verdict: **unclear** for weights; code **shippable**. Trained on COCO/MPII (paper, not read here).
- **Claim 13 - Lightweight OpenPose (Daniil-Osokin) is the nearest thing to a real clean reimplementation: Apache-2.0 code, PAF algorithm, trained on COCO from ImageNet-pretrained MobileNet v1.**
  - Source: https://raw.githubusercontent.com/Daniil-Osokin/lightweight-human-pose-estimation.pytorch/master/README.md | read 2026-11-24 | "This work heavily optimizes the OpenPose approach"; "Download pre-trained MobileNet v1 weights ... Train ... COCO 2017"; pre-trained checkpoint "has 40% of AP on COCO validation set". Repo LICENSE: "Apache License Version 2.0".
  - Confidence high on README facts. Licence: code Apache-2.0; the README has no weights-licence statement, and the weights are hosted on `download.01.org` (Intel). Remaining: (a) COCO terms (Claim 24); (b) the MobileNet v1 init weights came from a third-party repo (ImageNet lineage, Claim 28); (c) patent position of the PAF method (section 7: none found); (d) whether any code was copied from CMU's source (not checked). AP 40 is far below RTMPose's 75.8 (COCO val, different protocols). Verdict: **shippable with conditions**, but weak accuracy; useful only as the "PAF-style from paper" example.
- **Claim 14 - MediaPipe/BlazePose: Apache code; the pose model card says Apache-2.0; trained on Google's own data.**
  - Source: https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE (raw LICENSE header "Apache License Version 2.0" read) and the ML Kit pose model card PDF (https://developers.google.cn/static/ml-kit/images/vision/pose-detection/pose_model_card.pdf) | per a web search summary only; the PDF itself I did not open | "licensed under Apache License 2.0"; training images "85K" of fitness poses (summary wording).
  - Confidence low-medium (card seen through a search snippet; it is the ML Kit card, not necessarily the MediaPipe one). Verdict: **shippable with conditions** (open the actual card). Claude design inference: photo-real fitness data, likely poor on anime.
- **Claim 15 - Ultralytics YOLO-pose is AGPL-3.0.**
  - Source: https://raw.githubusercontent.com/ultralytics/ultralytics/main/LICENSE | "GNU AFFERO GENERAL PUBLIC LICENSE Version 3, 19 November 2007" | read 2026-11-24.
  - Confidence high. Implication: network-use and source-offer duties for anything that links or serves it. A commercial licence is sold by the vendor; I did not read it. Verdict: **research only**, unless a purchased licence is read.
- **Claim 16 - Anime-specific pose: only the AGPL Bizarre Pose Estimator found; weights unread (carried from Q12).**
  - Source: Q12 Claim 17: GitHub API for `ShuhongChen/bizarre-pose-estimator` reports AGPL-3.0.
  - Confidence high on that licence; I did not find a permissively licensed anime pose model (not exhaustive). Verdict: idea-only.
- **Claim 17 - MoveNet licence not confirmed.**
  - I could not open a MoveNet model page with a stated licence (Kaggle/TF Hub). **Not found.** Verdict: unclear; excluded.

---

## 4. Point tracking

- **Claim 18 - TAPNet/TAPIR: code and all released checkpoints are Apache-2.0; annotations are CC BY; source videos keep their own licences.**
  - Source: https://raw.githubusercontent.com/google-deepmind/tapnet/main/README.md | "License and Disclaimer" | read 2026-11-24 | "All pre-trained model checkpoints released in this repository ... (including TAP-Net, TAPIR, BootsTAPIR, TAPNext, TAPNext++, and TRAJAN weights) are also licensed under Apache 2.0." HF API `google/tapnet`: `license:apache-2.0`.
  - Confidence high. Evidence: licence statement by the rights holder. Implication: this is the only tracker whose **weights licence is stated in words**. Training data: README gives instructions for training on Kubric (synthetic); the Kubric asset licences were **not read**. TAP-Vid benchmark videos (DAVIS/Kinetics) carry their own licences, but that only matters for evaluation, not for using the checkpoint. A patent family exists (section 7). Verdict: **shippable with conditions** (patent read; Kubric/BootsTAP data lineage).
- **Claim 19 - PIPs and PIPs++ are MIT (code).**
  - Source: https://raw.githubusercontent.com/aharley/pips/main/LICENSE and https://raw.githubusercontent.com/aharley/pips2/master/LICENSE | "MIT License Copyright (c) 2022 Adam W. Harley" | read 2026-11-24.
  - Confidence high on code. Weights licence and training data (FlyingThings++ lineage) not read. Verdict: code shippable; weights **unclear**.
- **Claim 20 - Lucas-Kanade optical flow in OpenCV is the permissive baseline.**
  - Source: Q12 Claim 12 (OpenCV LICENSE header, "Apache License Version 2.0"), re-stated not re-read. Algorithm needs no weights.
  - Confidence high. Verdict: **shippable** (patent position of classic LK not checked; widely implemented; Claude design inference: low risk).
- **Claim 21 - CoTracker stays research-only.**
  - Source: Q12 Claim 13: `LICENSE.md` "Attribution-NonCommercial 4.0 International" (carried, not re-read this session). Verdict: **research only**.

---

## 5. Image-quality metrics

- **Claim 22 - Code for piq, torchmetrics, kornia, scikit-image is permissive; learned weights are a separate question.**
  - Source: raw LICENSE files of `photosynthesis-team/piq`, `Lightning-AI/torchmetrics`, `kornia/kornia` (all "Apache License Version 2.0") and `scikit-image/scikit-image` (`LICENSE.txt` "License: BSD-3-Clause") | read 2026-11-24.
  - Confidence high on code. Implication: SSIM, PSNR, MS-SSIM, FSIM-type formulas and BRISQUE-type pipelines can be taken from these libraries without learned weights. I did not read which weights each downloads or their terms. Verdict: **shippable** for formula-only metrics; learned ones need the weights' chain.
- **Claim 23 - LPIPS code is BSD-2; its weights sit on an ImageNet-trained backbone and on a human-judgment dataset.**
  - Source: https://raw.githubusercontent.com/richzhang/PerceptualSimilarity/master/LICENSE | "Copyright (c) 2018, Richard Zhang ... Redistribution and use in source and binary forms, with or without modification, are permitted" | read 2026-11-24. README: "perceptual metric (LPIPS) and dataset (BAPPS)"; requires "torchvision".
  - Confidence high on licence, medium on the weights chain (README lines and a torchvision doc note, not a weights licence). The torchvision models page says: "It is your responsibility to determine whether you have permission to use the models for your use case" and notes weights "may have their own licenses or terms and conditions derived from the dataset used for training" (https://docs.pytorch.org/vision/stable/models.html, read). ImageNet's own terms page could not be opened (connection refused), so I cannot quote them. DISTS (MIT, Q12) has the same shape. Verdict: **shippable with conditions** for a diagnostic metric (never in a shipped path until the ImageNet and BAPPS terms are read).
- **Claim 24 - FLIP is BSD-3 and has no learned weights.**
  - Source: https://raw.githubusercontent.com/NVlabs/flip/main/LICENSE | "BSD 3-Clause License Copyright (c) 2020-2025, NVIDIA CORPORATION & AFFILIATES" | read 2026-11-24.
  - Confidence high. Verdict: **shippable** (error map for flat renders; patent not checked).

---

## 6. Matting, segmentation, matchers

- **Claim 25 - BiRefNet is MIT; RMBG is not; a README line mixes the two.**
  - Source: https://raw.githubusercontent.com/ZhengPeng7/BiRefNet/main/LICENSE ("MIT License Copyright (c) 2024 ZhengPeng"), https://huggingface.co/api/models/ZhengPeng7/BiRefNet (`license:mit`), https://huggingface.co/api/models/briaai/RMBG-2.0 (`license:other`, name "bria-rmbg-2.0") | read 2026-11-24. BiRefNet README: "this project trained BiRefNet with their **high-quality private data** ... their weights are for only **non-commercial use**" (about RMBG-2.0; the sentence is ambiguous on whose weights used that data).
  - Confidence high on licences, low on the ambiguous sentence. Training sets listed: DIS5K-TR, DUTS, HRSOD, UHRSD, P3M-10k, "TR-humans" (terms unread). Verdict: **shippable with conditions** (read training-set terms, resolve the README sentence with the maintainer). RMBG: **not shippable**.
- **Claim 26 - ToonOut: MIT weights fine-tuned from BiRefNet on a CC-BY 4.0 anime dataset.**
  - Source: https://huggingface.co/joelseytre/toonout (README front matter "license: mit"; "Fine-tuned on the ToonOut Dataset (1,228 images)"; "Training data: ToonOut Dataset (CC-BY 4.0)") and https://huggingface.co/api/datasets/joelseytre/toonout (`license:cc-by-4.0`) | read 2026-11-24.
  - Confidence high. Evidence: model card and API. Implication: the fine-tune data is clean on paper, but it inherits whatever BiRefNet base weights carry (Claim 25), and the 1,228 images' own copyright is whatever the dataset curators claim (CC BY 4.0 on the collection is not a guarantee about each artwork; Claude design inference). Verdict: **shippable with conditions**; best anime-matting candidate.
- **Claim 27 - SAM 2.1: Apache-2.0 code and weights.**
  - Source: https://raw.githubusercontent.com/facebookresearch/sam2/main/LICENSE ("Apache License Version 2.0") and https://huggingface.co/api/models/facebook/sam2.1-hiera-large (`license:apache-2.0`) | read 2026-11-24.
  - Confidence high. Training data (SA-V) terms not read here. Verdict: **shippable with conditions**.
- **Claim 28 - MatAnyone is non-commercial.**
  - Source: https://raw.githubusercontent.com/pq-yang/MatAnyone/main/LICENSE | "S-Lab License 1.0 ... Redistribution and use for non-commercial purpose" | read 2026-11-24.
  - Confidence high. Verdict: **research only**. Alternatives above (BiRefNet/ToonOut/SAM 2.1) cover masks; none provides video alpha matting under a clear licence (not found).
- **Claim 29 - LightGlue: Apache-2.0 code and weights, with a stated SuperPoint exception; DISK follows Apache-2.0; ALIKED is BSD-3.**
  - Source: https://raw.githubusercontent.com/cvg/LightGlue/main/README.md | "License" | read 2026-11-24 | "The pre-trained weights of LightGlue and the code provided in this repository are released under the Apache-2.0 license. DISK follows this license as well but SuperPoint follows a different, restrictive license (this includes its pre-trained weights and its inference file)."
  - Confidence high. Training data for the LightGlue weights not read. Verdict: **shippable with conditions** when paired with DISK, ALIKED or SIFT, never SuperPoint.
- **Claim 30 - SuperPoint uses the same CMU-style academic template and is non-commercial.**
  - Source: https://raw.githubusercontent.com/magicleap/SuperPointPretrainedNetwork/master/LICENSE | "SUPERPOINT: SELF-SUPERVISED INTEREST POINT DETECTION AND DESCRIPTION SOFTWARE LICENSE AGREEMENT ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY" | read 2026-11-24.
  - Confidence high. Verdict: **research only**. Magic Leap patent status not searched (a Google Patents query returned HTTP 503).
- **Claim 31 - XFeat: Apache-2.0; training needs MegaDepth and a COCO subset.**
  - Source: https://raw.githubusercontent.com/verlab/accelerated_features/main/README.md | read 2026-11-24 | "you will need MegaDepth & COCO_20k subset of COCO2017 dataset"; "Please check COCO terms of use before ..." The README's licence badge and section read "Apache_2.0".
  - Confidence high on code; the README does not state a separate weights licence. Verdict: **shippable with conditions** (COCO terms; MegaDepth terms unread; weights licence to confirm with the authors).
- **Claim 32 - DISK and LoFTR have Apache-2.0 repos; weights and dataset terms are not stated.**
  - Source: raw `LICENSE.txt` of `cvlab-epfl/disk` and `LICENSE` of `zju3dv/LoFTR`, both "Apache License Version 2.0" | read 2026-11-24. DISK README: checkpoint `depth-save.pth` trained on a dataset downloaded by `download_dataset` (~164 GB, MegaDepth-style lineage; terms unread).
  - Confidence high on code, none on weights data. Verdict: DISK **shippable with conditions** (LightGlue states it follows Apache); LoFTR weights **unclear** (trained on ScanNet/MegaDepth per the paper, terms unread).

---

## 7. Patents and clean-room reimplementation (owner addendum)

**Scope and limits.** This section reports what I could find; it is not a freedom-to-operate search and not legal advice. Method: Google Patents' public search endpoint (`patents.google.com/xhr/query`), 2026-11-24, with queries by phrase, assignee and inventor; a few later queries returned HTTP 503 and were not retried (Magic Leap, Meta, Google "temporal refinement"). Full-text claim reading was possible only for pages that loaded; the claims of the DeepMind documents were beyond the first 100,000 characters of the page and were **not read**.

- **Claim 33 - Copyright and patents are separate rights, and algorithms are not categorically unpatentable.**
  - This is a statement of general law that I did not source from a page in this session; treat it as Claude design inference plus owner-advised context: copyright protects the expression (code, a trained weights file as a work, if at all), while a patent protects a claimed method or system for 20 years from filing in most jurisdictions, regardless of who wrote the code. Software methods are patentable in the US and in the EU where they have a "technical effect" (conditions differ; a lawyer should confirm). The one dated figure on the pages I read is the DeepMind family's stated anticipated expiry of 2043-03-07 (Claim 35). A clean-room reimplementation avoids copyright and licence-contract claims; it does **not** avoid patent claims.
- **Claim 34 - Part Affinity Fields / OpenPose: I found no patent or application from CMU or the inventors; the CMU licence has no patent clause.**
  - Source: Google Patents queries run 2026-11-24: `q="part affinity fields"` returned 3,411 results, none with CMU as assignee in the first page (StradVision US10635917B1, EP3690720B1; Canon US11127189B2; Microsoft US11645506B2 "Neural network for skeletons from input images" cite PAFs as a component); `assignee=Carnegie Mellon University` with `q="part affinity"` returned 0; `q=openpose` with assignee CMU returned 0; `inventor=Yaser Sheikh` with assignee CMU returned 5 unrelated patents (motion capture, relighting, textureless-object pose EP3420532B1 / US10535155B2 "articulated pose estimation", 2017-10-24 priority). A separate web search for "part affinity fields" patents found only the papers (e.g. https://arxiv.org/abs/1611.08050, "Realtime Multi-Person 2D Pose Estimation using Part Affinity Fields").
  - Confidence medium: absence in one search tool is not proof, and CMU patent US10535155B2 (priority 2017-10-24, "Systems and methods for articulated pose estimation"; Google Patents listed its assignee as Carnegie Mellon University in one query and as Toyota Motor Engineering & Manufacturing North America in another, so ownership is unresolved, snippet: "training a convolutional neural network for ... pose") is a **related CMU pose patent** that I did not read in full, so a lawyer should check whether it reads on a PAF-style reimplementation. Third-party patents (Microsoft, Canon, StradVision) use PAFs inside their own claims and are a reminder that applications built around PAFs exist, not that PAFs are claimed. The OpenPose licence text contains neither the word "patent" nor an express patent licence. The papers' own text on patents was not read.
- **Claim 35 - TAP/TAPIR: a DeepMind patent family on tracking query points exists, with a granted EP patent and a pending US application.**
  - Source: https://patents.google.com/patent/WO2023170070A1/en | "Tracking query points in videos using neural networks" | read 2026-11-24 | assignee DeepMind Technologies Ltd, inventors "Carl Doersch, Ankush Gupta, Larisa Markeeva, Klaus Greff, Andrea Tagliasacchi, Adria Recasens Continente, Yusuf Aytar, Joao Carreira, Andrew Zisserman, Yi Yang", priority 2022-03-07, published 2023-09-14. The WO page shows "Ceased" (an assumption, as the page itself notes) because PCT phases end; the family continues as **EP4469978B1** (assignee GDM Holding LLC, B1 granted 2026-07-01, status "Active", "anticipated expiration of 2043-03-07", claim 1 "A method performed by one or more computers, the method comprising:", designated states include DE, FR, GB, IT, NL, ES) and **US20250191194A1** ("Tracking query points in videos using point tracking neural networks", published 2025-06-12, status "Pending"); JP, KR, CN counterparts are listed. Related DeepMind applications on point trajectories: WO2024184516A1 (animating images), WO2025046003A1 (controlling agents), WO2026076139A1 (tracking query points, 2024-10-01 priority).
  - Confidence high that the family exists and is live; **low** on scope: claims were not read, and that the family covers TAPIR specifically is my inference from matching inventor names and title (the TAPIR paper is https://arxiv.org/abs/2306.08637, "TAPIR: Tracking Any Point with per-frame Initialization and temporal Refinement"; inventor overlap, not a claim chart). Licence interaction: the tapnet LICENSE is Apache-2.0, whose section 3 reads "each Contributor hereby grants to You a perpetual, worldwide, non-exclusive, no-charge, royalty-free, irrevocable ... patent license to make, have made, use ... the Work, where such license applies only to those patent claims licensable by such Contributor that are necessarily infringed by their Contribution(s)". That covers use of **their code and checkpoints**; it does not cover our own from-scratch reimplementation (Claude design inference; a lawyer should confirm). Net: **use the Apache TAPIR checkpoint as released; do not write a TAPIR clone**.
- **Claim 36 - RTMPose/SimCC: no patent found by the authors or OpenMMLab; only third-party applications that use it.**
  - Source: Google Patents `q="RTMPose" OR "real-time multi-person pose" simcc` | 32 results, e.g. CN119723666A, CN121767437A, CN120147349A, CN120954097B (all Chinese applications applying SimCC/RTMPose in other domains), none assigned to OpenMMLab or Shanghai AI Lab | read 2026-11-24.
  - Confidence low-medium (title/snippet level; assignee-restricted queries for OpenMMLab were not run). Verdict: no patent block found.
- **Claim 37 - Masked phase correlation: no patent on Padfield's method found; hits are unrelated applications of masked correlation.**
  - Source: Google Patents `q="padfield" masked phase correlation registration` | 12 results (GE, Optos, CEA ...), none the Padfield method; `inventor=Padfield&q="phase correlation" mask registration` returned 0 | read 2026-11-24.
  - Confidence low-medium. Implication: the OpenCV/scikit-image route (Q10 Claim on `phase_cross_correlation`) is permissive on code; no patent block found. Not checked: US patents of the general phase-correlation technique (expired by age for the 1975/1990s ones is a Claude design inference).
- **Claim 38 - DINO-style embeddings: no patent found by the authors' assignee.**
  - Source: Google Patents `q="self-distillation with no labels"` (167 results, none from Meta/Facebook in the first page: Yeda, Huawei, PAIGE, Adobe ...); `inventor=Mathilde Caron` returned 4 Google patents (visual entity recognition, variable patch size ViT training US20240169715A1 ...), none on the DINO method itself | read 2026-11-24. The Meta-assignee query returned 5 unrelated patents; a more specific query failed with HTTP 503.
  - Confidence low. DINOv2 is Apache-2.0 per Q12 Claim 11/ Q11 table (code and weights). Verdict: no patent block found; incomplete search.
- **Claim 39 - What the owner's thesis needs, point by point.**
  - **(a) Train from scratch on permissive data:** the data must be permissive in the sense of the **images' own terms**. COCO: annotations are CC BY 4.0, images are under Flickr terms, per the COCO text as quoted on a Hugging Face dataset card (https://huggingface.co/datasets/shunk031/MSCOCO/raw/main/README.md, read: "The annotations ... are licensed under a Creative Commons Attribution 4.0 License"; "The COCO Consortium does not own the copyright of the images. Use of the images must abide by the Flickr Terms of Use."). I could not open cocodataset.org's own terms page (it returned a GitHub 404 for the direct path; the home page text did not include the terms) so this is secondary evidence. MPII's terms page (https://www.mpi-inf.mpg.de/departments/computer-vision-and-machine-learning/software-and-datasets/mpii-human-pose-dataset) was read and contains no licence text I could find. CrowdPose, Halpe, COCO-WholeBody, AI Challenger, UBody: **not read**.
  - **(b) The backbone chain:** most pose and matcher models start from ImageNet-pretrained backbones (Claims 13, 23). Whether ImageNet-derived weights can ship is a separate legal question that I could not resolve (ImageNet site refused my connection).
  - **(c) What stays risky even after a clean build:** the patent in Claim 35; any CMU patent not found by my search; contract terms (CMU licence applies to anyone who downloaded or used the Software, so clean-room means the implementer must **not** have copied or used CMU code; Claude design inference); and the evidence trail (document that the implementer used the paper only).
  - **(d) What a legal read should confirm:** whether trained weights are protectable as a work or only by contract; whether ImageNet-lineage and COCO-Flickr images allow commercial model weights to ship; the scope of EP4469978B1 / US20250191194A1 against a tracker we ship; whether CMU's patents (e.g. US10535155B2) read on a PAF-style detector; and whether our shipped game needs to ship any of this at all (see decision table: for metrics used only at development time and not in the shipped build, the question narrows).

---

## 8. What could not be found

- A repository or file named `libdpopenpose` (only the `vitis::ai::OpenPose` API and the `openpose_pruned_0_3` model zoo entry).
- How AMD obtained the openpose model weights (from scratch on AI Challenger, or converted from CMU); the zip was not opened.
- The CMU/FlintBox commercial agreement text (still the owner's quote only); whether it covers pretrained weights.
- CMU's PAF papers' patent or reuse language (not read); the full text of CMU patent US10535155B2 (not read).
- The DeepMind patent claims (beyond claim 1's first line) and any chart against TAPIR.
- Patent searches for Magic Leap/SuperPoint, Meta/DINO (specific), and Google "temporal refinement": HTTP 503.
- Licence text for COCO on cocodataset.org, MPII, CrowdPose, Halpe, COCO-WholeBody, AI Challenger, UBody, DIS5K, MegaDepth, ScanNet, SA-V, Kubric assets, BAPPS, ImageNet.
- Weights licences for HRNet, PIPs, LoFTR, XFeat, MoveNet; a stated weights licence for MMPose/RTMPose checkpoints.
- A permissively licensed anime-specific pose estimator; a permissively licensed video alpha-matting tool.
- A true clean-room paper reimplementation with its own from-scratch weights and a documented data chain (Lightweight OpenPose is the closest; it initialises from MobileNet v1 ImageNet weights).

## 9. Disagreements and tensions kept

- **Owner: copyright covers the code, weights/data are the real restriction.** Support: the CMU "Software" definition is about code copies and derivatives made by the licensee (Claim 1), so a from-scratch model sits outside it. Against: patents are a third layer the owner's statement omits (Claim 35 shows a live family on tracking; none found on PAFs, but search was partial), and converted weights are explicitly the weak point. Both are kept; no side is settled by a lawyer.
- **Hugging Face tags versus origin.** The tags say `openrail`/`apache-2.0`; the lineage may say CMU. The tag is the labeller's claim, not the original rights holder's grant (Claim 7).
- **Apache-2.0 and the TAPIR patent.** Apache-2.0 patent grant (Claim 35) protects users of the official code; it is silent for a reimplementation. Safer to use the official checkpoint than to rewrite it.
- **AMD zoo licence.** The 1.4 zoo README says the zoo is Apache-2.0; the later non-commercial agreement covers a different model list. Whether OpenPose falls under either is not stated for the weights.

---

## 10. Decision table

| Tool needed | Recommended shippable option | Conditions | Residual risk | What a legal read should confirm |
| --- | --- | --- | --- | --- |
| OpenPose (limb coupling, keypoints) | DWPose (Apache code; HF weights `apache-2.0`) or RTMPose/RTMO via MMPose | Read COCO-WholeBody/UBody/Body8 data terms; keep notices; keep own joints for the locked still | Weights chain beyond HF tag; anime domain gap (inference); COCO images under Flickr terms | Whether weights trained on COCO can ship commercially; that DWPose weights are not derived from CMU |
| OpenPose via AMD "libdpopenpose" | none (unclear) | do not use; model weights lineage unknown, DPU hardware | Hidden CMU lineage | Only if AMD states the origin in writing |
| OpenPose via ControlNet annotator / pytorch-openpose | none | research only; CMU licence file sits in the folder; converted caffemodel | CMU terms clearly apply | n/a |
| Lightweight OpenPose (PAF reimplementation) | usable as backup | COCO terms; MobileNet v1 init chain; confirm no CMU code copied | AP ~40, poor accuracy; PAF patent not found, search partial | Weights hosting licence; patent read |
| CoTracker (point tracking) | TAPIR/TAPNet official Apache-2.0 checkpoint; OpenCV Lucas-Kanade as baseline | Use released checkpoint, do not reimplement; Kubric asset terms; keep notices | Live DeepMind patent family on tracking query points (EP granted, US pending) | Scope of EP4469978B1 / US20250191194A1 vs our use; whether Apache s.3 suffices |
| pyiqa / learned IQA | piq/torchmetrics/kornia/scikit-image code for formula metrics; FLIP; LPIPS/DISTS as diagnostics only | Formula metrics ship; learned metrics stay out of shipped path until backbone and BAPPS/ImageNet terms are read | ImageNet/BAPPS lineage unread | Whether LPIPS/DISTS weights are shippable |
| Q-Align / OneAlign | none | research only (S-Lab; HF card conflicts, Q11) | n/a | n/a |
| RMBG | BiRefNet (MIT) or ToonOut (MIT weights, CC BY 4.0 data) | Training-set terms (DIS5K etc.); resolve README sentence on RMBG data | Data lineage unread; artwork copyright inside ToonOut set | DIS5K/DUTS terms; ToonOut dataset provenance |
| MatAnyone (video matting) | SAM 2.1 (Apache) for masks; no clean alpha-video tool found | Read SA-V terms | Mask not alpha | SA-V terms |
| SuperPoint | DISK + LightGlue, or XFeat | Never SuperPoint; MegaDepth/COCO terms | Training-data terms unread; weights licence for XFeat not stated | MegaDepth, COCO terms; XFeat weights licence |
| LoFTR family | not recommended | weights unread | Unknown | Dataset terms |
| YOLO-pose | none | AGPL-3.0; commercial licence not read | Copyleft | Only if a licence is bought |
| Masked phase correlation, ECC, LK | OpenCV/scikit-image (Apache/BSD) | none beyond notices | No patent found (search partial) | Quick patent check on any commercial feature of the exact method |
| DINO-style embeddings | DINOv2 (Apache code and weights, Q12) | Read training-data statement | No patent found | LVD-142M terms |
| Clean-room reimplementation (owner thesis) | Possible for plain algorithms (LK, correlation, own metrics) | Document paper-only trail; train on data whose image terms are read | Patents; training-image copyright; backbone init | Whether trained weights are protectable; patent clearance on any method with a live family |

---

## 11. Self-check (10 random sourced claims re-opened)

Re-fetched on 2026-11-24 and text-matched (a phrase count of 1 or more on a fresh curl):

| Claim | Check | Result |
| --- | --- | --- |
| 1 | OpenPose LICENSE: "Software" definition text; "patent" count | confirmed (count 0) |
| 10 | DWPose README "replace Openpose with DWPose" | confirmed |
| 4 | v1.4 README row "cf_openpose_aichallenger ... ai_challenger" and "licensed under Apache License Version 2.0" | confirmed |
| 5 | ControlNet `annotator/openpose/LICENSE` opens with the OpenPose agreement | confirmed |
| 6 | Hzzone README "directly converted from openpose caffemodel" | confirmed |
| 8 | CompVis LICENSE para 5 flow-down sentence | confirmed |
| 18 | tapnet README: "All pre-trained model checkpoints ... also licensed under Apache 2.0" | confirmed |
| 29 | LightGlue README licence paragraph | confirmed |
| 13 | Lightweight OpenPose README "40% of AP" | confirmed |
| 26 | ToonOut card "license: mit" and "(CC-BY 4.0)" | confirmed |

Result: 10 of 10 matched. Claims 2 and 35 (Vitis-AI tree, Google Patents pages) were read once in the first pass only; a re-query of Google Patents returned HTTP 503. Items not re-verifiable and flagged in the text: Claim 14 (MediaPipe card seen via search summary), Claim 39 COCO terms (secondary quote), Claim 17 (nothing found).
