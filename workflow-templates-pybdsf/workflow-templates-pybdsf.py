import os
import pathlib
import shutil

import reframe as rfm
import reframe.utility.sanity as sn
from reframe.core.builtins import (
    parameter, performance_function, run_after, run_before, sanity_function, variable)

from benchmarks.modules.utils import ContainerTest


@rfm.simple_test
class PyBDSFWorkflowTemplate(ContainerTest):
    """
    Run the PyBDSF source finding workflow template (SWF-010) from
    https://gitlab.com/ska-telescope/src/sd/utilities/ska-src-workflow-templates/-/tree/main/src/ska_src_workflow_templates/templates/source_finding
    on a single continuum image.

    The default input is ``data/mom0.fits`` from the workflow templates
    repository, a small image that downloads in a second.  To test on a
    realistic image, use the DSC-065 AA2 MFS image
    (``ws_AA2_240.0min_6912channels_3.4s_21.7kHz_120.0MHz_robm1_mask-MFS-image-pb.fits``,
    16384 x 16384 pixels, 1 GiB) when it is available from Rucio, in the dataset
    ``srcnet_sd.comm:eb-dsc-065.AA2_240.0min_6912channels_3.4s_21.7kHz_120.0MHz_fits``,
    with ``-S image_path=<local copy>`` (or ``-S image_url=<url>``).
    """

    bench_name = "PyBDSF_Workflow_Template"
    tags = {"srcnet", "source-finding"}

    # The image needs the workflow templates and PyBDSF in a venv at $VENV
    # (/opt/venv-pybdsf), as built by
    # ska-src-science-containers dsc/dsc57-dsc65/jupyter-astropy-pybdsf-headless
    container_image = 'docker://spsrc26.iaa.csic.es/srcnet/jupyter-astropy-pybdsf-headless'
    container_python = variable(str, value='/opt/venv-pybdsf/bin/python', loggable=True)

    # Where to get the input image from.  By default the test downloads the
    # small mom0.fits image from the workflow templates repository.  You can use
    # another FITS image if it is available, for example the DSC-065 AA2 MFS
    # image from Rucio (see the class docstring): set ``image_path`` to a local
    # copy, which takes precedence over ``image_url``, or ``image_url`` and
    # ``image_name`` to download it.  The URL goes through a shell, so it must
    # not contain ``&``.
    image_url = variable(
        str,
        value='https://gitlab.com/ska-telescope/src/sd/utilities/ska-src-workflow-templates/-/raw/main/data/mom0.fits',
        loggable=True,
    )
    image_path = variable(str, value='', loggable=True)
    image_name = variable(str, value='mom0.fits', loggable=True)

    # Fewest sources the test accepts.  Raise it for a larger image: the
    # DSC-065 image gives about 12000.
    min_sources = variable(int, value=1, loggable=True)

    # PyBDSF mostly runs on one core, so this mainly sets ``ncores`` for the
    # parts of the algorithm that do use more.  The DSC-065 image needs about
    # 30 GB of memory, the default image almost none.
    cpus_per_task = parameter([16])
    time_limit = '2h'

    # Wall time (s) of the reference run, used for the STARS score.
    reference_time = 1200.0

    output_subdir = 'pybdsf'

    @run_before('setup')
    def set_workflow_command(self):
        self.skip_if(
            not (self.image_url or self.image_path),
            'Set the input image with -S image_url=<url> or -S image_path=<local file>')
        if self.image_path:
            self.skip_if(not os.path.isfile(self.image_path),
                         f'image_path {self.image_path} does not exist')
            self.image_name = os.path.basename(self.image_path)
        else:
            self.dataset = [{"filename": self.image_name, "url": self.image_url}]

        # Run the template as a module so that the test needs no wrapper
        # script inside the container.  Intermediate slices go to the work
        # directory, so keep that on the (bound) output directory.  The
        # command must not contain single quotes, it is echoed into a script.
        self.container_cmd = (
            f'{self.container_python} '
            '-m ska_src_workflow_templates.templates.source_finding.pybdsf '
            f'--input_data {self.container_datadir}/{self.image_name} '
            f'--output_dir /output/{self.output_subdir} '
            '--work_dir /output '
            f'--ncores {self.cpus_per_task}'
        )
        self.execute_script = self.container_cmd
        self.env_variables['OMP_NUM_THREADS'] = '1'
        self.env_variables['MPLBACKEND'] = 'Agg'

    @run_after('setup')
    def stage_local_image(self):
        # Only the singularity path stages data on the host.  The container
        # schedulers download the image in the container instead.
        if not self.image_path:
            return
        if getattr(self.current_partition.scheduler, 'container_scheduler', False):
            self.skip_if(True, 'image_path is not supported on container schedulers, use image_url')
        dest = os.path.join(self.data_dir, self.image_name)
        if not os.path.isfile(dest):
            shutil.copyfile(self.image_path, dest)

    @run_before('run')
    def create_output_subdir(self):
        if getattr(self.current_partition.scheduler, 'container_scheduler', False):
            return
        os.makedirs(os.path.join(self.outputdir, self.output_subdir), exist_ok=True)

    def _catalogue(self, kind):
        """Glob for a catalogue written by the template.

        The template writes ``<image stem>.<slice>.pybdsf.<kind>.fits``.
        """
        return sn.glob(str(pathlib.Path(self.outputdir) / self.output_subdir / f'*.pybdsf.{kind}.fits'))

    @sanity_function
    def validate(self):
        if getattr(self.current_partition.scheduler, 'container_scheduler', False):
            return super().validate()
        return sn.all([
            super().validate(),
            sn.assert_eq(sn.count(self._catalogue('srl')), 1,
                         msg='expected exactly one source list'),
            sn.assert_eq(sn.count(self._catalogue('gaul')), 1,
                         msg='expected exactly one Gaussian list'),
            sn.assert_ge(self.n_sources(), self.min_sources,
                         msg='too few sources found'),
        ])

    def n_sources(self):
        # PyBDSF logs "Number of sources formed from Gaussians : N" for each
        # island group and then for the whole image, so take the last one.
        # The template logs to stderr.
        return sn.extractsingle(r'Number of sources formed from Gaussians\s+:\s+(\d+)',
                                self.stderr, 1, int, item=-1)

    @performance_function('sources')
    def source_count(self):
        return self.n_sources()
