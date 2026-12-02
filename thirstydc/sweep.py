from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

from . import model
from .config import OUTPUT_DIR, OUTPUT_FILEXT

def contour_title(variable):
    match variable:
        case "water_use":
            return "Water Usage against Temperature and Relative Humidity"
        case "latent_frac":
            return "Latent Heat Fraction against Temperature and Relative Humidity"
        case "t_exit":
            return "Exit Temperature against Temperature and Relative Humidity"


def contour_cbar_label(variable):
    match variable:
        case "water_use":
            return "Water Usage (L)"
        case "latent_frac":
            return "Latent Heat Fraction"
        case "t_exit":
            return "Exit Air Temperature ($^\\circ$ C)"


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


    def generate_contours(self, filename=None):
        """Generate a contour plot for each variable outputted by the model."""
        assert self.has_run(), "Sweep has not run, cannot generate contour"

        fileext = ".png"

        output_dir = Path("./plots")
        output_dir.mkdir(exist_ok=True)

        for variable in ["water_use", "latent_frac", "t_exit"]:
            name = filename or "contour_" + self.name()
            output_filename = name + "_" + variable + fileext
            output_path = output_dir / output_filename
            self.generate_single_contour(output_path, variable)


    def generate_single_contour(self, file, variable):
        """Generate a filled contour plot of one model output variable."""
        grid = self.data.pivot(index="rh", columns="t_dry", values=variable)

        x = grid.columns.to_numpy()   # dry-bulb temperatures
        y = grid.index.to_numpy()     # relative humidities
        z = grid.to_numpy()           # shape (len(y), len(x))

        fig, ax = plt.subplots(layout="constrained")

        cs = ax.contourf(x, y, z, levels=20, cmap="viridis")
        ax.set_title(contour_title(variable))
        ax.set_xlabel("Dry-Bulb Temperature ($^\\circ$ C)")
        ax.set_ylabel("Relative Humidity")

        cbar = fig.colorbar(cs)
        cbar.ax.set_ylabel(contour_cbar_label(variable))

        fig.savefig(file, dpi=200, transparent=False)
        plt.close(fig)
        

