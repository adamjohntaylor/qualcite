#!/usr/bin/env python3
"""
qdpx.py — unified dispatcher for the qdpx-augment skill (v1.3).

Routes a single spec JSON to one of four pipelines:

  build           — fresh build from a folder-of-folders of .txt files
  augment         — additive augmentation of an existing .qdpx
  reiterate       — fresh build whose sources come from an existing .qdpx
                    (preserves source GUIDs; optionally carries forward user codings)
  build+augment   — runs `build` (or `reiterate`) to a tempfile, then `augment`,
                    then writes the final output. Replaces the kind of bespoke
                    scripting needed for the v4 corpus-linguistic translation.

Usage:
    python3 qdpx.py <spec.json>

Mode is taken from spec["mode"]; if absent it is inferred from spec content:
  - has source_root              → build
  - has input_qdpx + codes (full codebook)  → reiterate
  - has input_qdpx (without codes)          → augment
  - has BOTH a "build" block and an "augment" block (or "build" + augment-keys at top level) → build+augment

Spec format for build+augment:
    {
      "mode": "build+augment",
      "output_qdpx": "/abs/path/to/final.qdpx",
      "user_name": "adam", "user_guid": "auto",
      "build":   { ... build_qdpx.py spec, sans output_qdpx ... },
      "augment": { ... augment_qdpx.py spec, sans input_qdpx and output_qdpx ... }
    }
"""
import os, sys, json, tempfile, argparse, shutil

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)


def _infer_mode(spec):
    if 'mode' in spec:
        return spec['mode']
    has_build = 'build' in spec
    has_augment = 'augment' in spec
    if has_build and has_augment:
        return 'build+augment'
    if 'source_root' in spec and 'augment' in spec:
        return 'build+augment'
    if 'source_root' in spec:
        return 'build'
    if 'input_qdpx' in spec and (spec.get('codes') or spec.get('preserve_user_codings')):
        return 'reiterate'
    if 'input_qdpx' in spec:
        return 'augment'
    raise ValueError("Cannot infer mode from spec; please set 'mode' explicitly "
                     "to one of: build, augment, reiterate, build+augment")


def _run_build(spec_path):
    from build_qdpx import build
    build(spec_path)


def _run_augment(spec_path):
    from augment_qdpx import augment
    augment(spec_path)


def dispatch(spec_path):
    with open(spec_path, encoding='utf-8-sig') as f:
        spec = json.load(f)
    mode = _infer_mode(spec)
    print(f"qdpx.py dispatcher → mode={mode!r}")

    if mode in ('build', 'reiterate'):
        # build_qdpx.py covers both: re-iterate is just build with input_qdpx.
        return _run_build(spec_path)

    if mode == 'augment':
        return _run_augment(spec_path)

    if mode == 'build+augment':
        # Stage 1: build to a tempfile
        out_qdpx = spec['output_qdpx']
        if not out_qdpx:
            raise ValueError("build+augment requires output_qdpx at the top level")
        user_name = spec.get('user_name', 'user')
        user_guid = spec.get('user_guid', 'auto')

        tmp = tempfile.mkdtemp(prefix='qdpx_dispatch_')
        try:
            stage1_qdpx = os.path.join(tmp, 'stage1.qdpx')
            build_spec = dict(spec.get('build') or {})
            # Inherit envelope unless build block already provides
            build_spec.setdefault('user_name', user_name)
            build_spec.setdefault('user_guid', user_guid)
            build_spec['output_qdpx'] = stage1_qdpx
            # If the dispatcher spec has top-level source_root etc but no build block,
            # fall back to top-level keys (single-block convenience form).
            if not spec.get('build'):
                for k in ('source_root', 'category_subpath', 'categories',
                          'filename_filter', 'use_sets', 'codes', 'case_classification',
                          'description', 'tokeniser', 'spacy_model',
                          'input_qdpx', 'preserve_source_guids',
                          'preserve_user_codings', 'user_coding_strategy',
                          'project_name'):
                    if k in spec and k not in build_spec:
                        build_spec[k] = spec[k]
            build_spec_path = os.path.join(tmp, 'build_spec.json')
            with open(build_spec_path, 'w') as f:
                json.dump(build_spec, f, indent=2)
            print(f"\n=== Stage 1: build → {stage1_qdpx} ===")
            _run_build(build_spec_path)

            # Stage 2: augment the build into the final output
            augment_spec = dict(spec.get('augment') or {})
            augment_spec['input_qdpx'] = stage1_qdpx
            augment_spec['output_qdpx'] = out_qdpx
            augment_spec.setdefault('user_guid', user_guid)
            augment_spec.setdefault('tokeniser', build_spec.get('tokeniser', 'regex'))
            augment_spec.setdefault('spacy_model', build_spec.get('spacy_model', 'en_core_web_sm'))
            augment_spec_path = os.path.join(tmp, 'augment_spec.json')
            with open(augment_spec_path, 'w') as f:
                json.dump(augment_spec, f, indent=2)
            print(f"\n=== Stage 2: augment {stage1_qdpx} → {out_qdpx} ===")
            _run_augment(augment_spec_path)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return

    raise ValueError(f"Unknown mode: {mode!r}")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('spec', help='Path to the unified qdpx spec JSON')
    args = p.parse_args()
    dispatch(args.spec)


if __name__ == '__main__':
    main()
