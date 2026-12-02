from pathlib import Path
import pandas as pd

from . import model
from .config import OUTPUT_DIR, OUTPUT_FILEXT

class Sweep:
    def __init__(self, energy, temp_range, rh_range, f_dry, nsteps):
        self.e_it = energy
        self.temp_range = temp_range
        self.rh_range = rh_range
        self.f_dry = f_dry
        self.nsteps = nsteps
        self.data = None


    def name(self) -> str:
        return "sweep_{}kWh_{}-{}C_{}-{}_{}_x{}".format(
            self.e_it,
            self.temp_range[0],
            self.temp_range[1],
            self.rh_range[0],
            self.rh_range[1],
            self.f_dry,
            self.nsteps
        )


    def output_filepath(self) -> Path:
        output_base = OUTPUT_DIR

        output_filestr = self.name() + OUTPUT_FILEXT

        return output_base / output_filestr


    def has_run(self) -> bool:
        """Returns True if the sweep has already been performed."""
        return self.data is not None


    def run(self):
        """Run the model sweep, saving the results internally."""
        self.data = model.sweep(self.e_it, self.temp_range, self.rh_range, self.f_dry, self.nsteps)


    def get_data(self) -> pd.DataFrame:
        """Get the internal result data."""
        return self.data
    

    def write_to_file(self):
        """Write to a Parquet file in output/."""
        assert self.has_run(), "Sweep has not run, cannot write to file"

        output_path = self.output_filepath()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        self.data.to_parquet(output_path, index=False)


    def generate_contour(self, filename=None):
        """Generate a contour plot."""
        assert self.has_run(), "Sweep has not run, cannot generate contour"

        outputfile = filename or "contour" + self.name() + ".png"
        # todo
        pass