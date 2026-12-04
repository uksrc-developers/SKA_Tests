# PyBDSF workflow template

ReFrame test for the PyBDSF source finding workflow template (SWF-010) from
[ska-src-workflow-templates](https://gitlab.com/ska-telescope/src/sd/utilities/ska-src-workflow-templates/-/tree/main/src/ska_src_workflow_templates/templates/source_finding).
It runs the template, unchanged, on one continuum image inside a container and
checks that it writes a source list and a Gaussian component list with a
plausible number of sources.

The default input is `data/mom0.fits` from the workflow templates repository, a
57 x 47 pixel image that the test downloads itself.

You can use another FITS image if it is available.  For a realistic test, use
the DSC-065 AA2 MFS image
`ws_AA2_240.0min_6912channels_3.4s_21.7kHz_120.0MHz_robm1_mask-MFS-image-pb.fits`
(16384 x 16384 pixels, 1 GiB) from the SRCNet Rucio dataset
`srcnet_sd.comm:eb-dsc-065.AA2_240.0min_6912channels_3.4s_21.7kHz_120.0MHz_fits`.
It is not available over a public URL, so download it with the Rucio client
first and point the test at it.

## Usage

From the top-level directory of the repository, with the
[ExCALIBUR tests](https://github.com/uksrc-developers/uksrc-excalibur-tests) framework installed and
`RFM_CONFIG_FILES` set (the test imports `benchmarks.modules.utils`):

```sh
reframe -c workflow-templates-pybdsf -r --performance-report
```

With a local copy of the DSC-065 image:

```sh
reframe -c workflow-templates-pybdsf -r --performance-report \
    -S image_path=/path/to/ws_AA2_240.0min_6912channels_3.4s_21.7kHz_120.0MHz_robm1_mask-MFS-image-pb.fits \
    -S min_sources=1000
```

## Options

* `image_url`: URL of the FITS image, downloaded with `wget` (default: the
  `mom0.fits` URL above).  It must not contain `&`.  Set `image_name` to the
  file name if you change it.
* `image_path`: local FITS image, copied to the test's data directory.  Takes
  precedence over `image_url`.  Singularity only.
* `container_image`: container with the workflow templates and PyBDSF installed
  in the virtual environment `container_python`
  (default `/opt/venv-pybdsf/bin/python`).  The default image is built from
  `dsc/dsc57-dsc65/jupyter-astropy-pybdsf-headless` in
  [ska-src-science-containers](https://gitlab.com/ska-telescope/src/ska-src-science-containers).
* `min_sources`: smallest number of sources the test accepts (default 1; the
  default image gives 6 and the DSC-065 image about 12000).

## Resources

PyBDSF mostly runs on one core.  The default image takes a few seconds.  The
DSC-065 image needs about 30 GB of memory and takes about 20 minutes with 16
cores.

## Performance variables

* `sources`: number of sources found.
* `STARSscore`: wall time divided by the reference time.
