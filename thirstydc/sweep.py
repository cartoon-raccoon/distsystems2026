from pathlib import Path
import pandas as pd

from . import model
from .config import OUTPUT_DIR, OUTPUT_FILEXT

# TODO: move to script.
# def contour_title(variable):
#     match variable:
#         case "water_use":
#             return "Water Usage against Temperature and Relative Humidity"
#         case "latent_frac":
#             return "Latent Heat Fraction against Temperature and Relative Humidity"
#         case "t_exit":
#             return "Exit Temperature against Temperature and Relative Humidity"


# def contour_cbar_label(variable):
#     match variable:
#         case "water_use":
#             return "Water Usage (L)"
#         case "latent_frac":
#             return "Latent Heat Fraction"
#         case "t_exit":
#             return "Exit Air Temperature ($^\\circ$ C)"


class Sweep:
    def __init__(self, energy, temp_range, rh_range, f_dry, nsteps):
        self.e_it = energy
        self.temp_range = temp_range
        self.rh_range = rh_range
        self.f_dry = f_dry
        self.nsteps = nsteps
        self.full_data = None
        self.min_data = None


    def name(self, min=False, var=None) -> str:
        if not min:
            return "sweep_{}kWh_{}-{}C_{}-{}_{}_x{}".format(
                self.e_it,
                self.temp_range[0],
                self.temp_range[1],
                self.rh_range[0],
                self.rh_range[1],
                self.f_dry,
                self.nsteps
            )
        else:
            return "minsweep_{}_{}kWh_{}-{}C_{}-{}_{}_x{}".format(
                var,
                self.e_it,
                self.temp_range[0],
                self.temp_range[1],
                self.rh_range[0],
                self.rh_range[1],
                self.f_dry,
                self.nsteps
            )


    def output_filepath(self, min=False, var=None) -> Path:
        output_base = OUTPUT_DIR

        output_filestr = self.name(min, var) + OUTPUT_FILEXT

        return output_base / output_filestr


    def has_run(self) -> bool:
        """Returns True if the sweep has already been performed."""
        return self.full_data is not None


    def run(self):
        """Run the model sweep, saving the results internally."""
        self.full_data = model.sweep(self.e_it, self.temp_range, self.rh_range, self.f_dry, self.nsteps)

    def min_run(self):
        """Run the min sweep, saving the results internally."""
        self.min_data = model.min_sweep(self.e_it, self.temp_range, self.rh_range, self.f_dry, self.nsteps)


    def get_data(self) -> pd.DataFrame:
        """Get the internal result data. Returns None if the sweep has not yet run."""
        return self.full_data


    def get_min_data(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Get the internal result data for the minsweep. Returns None if the sweep has not yet run."""
        return self.min_data
    

    def write_to_file(self):
        """Write to a Parquet file in output/."""
        assert self.has_run(), "Sweep has not run, cannot write to file"

        if self.full_data is not None:
            output_path = self.output_filepath(False)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            self.full_data.to_parquet(output_path, index=False)

        if self.min_data is not None:
            output_path = self.output_filepath(True, "temp")
            output_path.parent.mkdir(parents=True, exist_ok=True)

            self.min_data[0].to_parquet(output_path, index=False)

            output_path = self.output_filepath(True, "rh")
            self.min_data[1].to_parquet(output_path, index=False)

# TODO: move this to external script.
    # def generate_contours(self, filename=None):
    #     """Generate a contour plot for each variable outputted by the model."""
    #     assert self.has_run(), "Sweep has not run, cannot generate contour"

    #     fileext = ".png"

    #     output_dir = Path("./plots")
    #     output_dir.mkdir(exist_ok=True)

    #     for variable in ["water_use", "latent_frac", "t_exit"]:
    #         name = filename or "contour_" + self.name()
    #         output_filename = name + "_" + variable + fileext
    #         output_path = output_dir / output_filename
    #         self.generate_single_contour(output_path, variable)


    # def generate_single_contour(self, file, variable):
    #     """Generate a filled contour plot of one model output variable."""
    #     grid = self.full_data.pivot(index="rh", columns="t_dry", values=variable)

    #     x = grid.columns.to_numpy()   # dry-bulb temperatures
    #     y = grid.index.to_numpy()     # relative humidities
    #     z = grid.to_numpy()           # shape (len(y), len(x))

    #     fig, ax = plt.subplots(layout="constrained")

    #     cs = ax.contourf(x, y, z, levels=20, cmap="viridis")
    #     ax.set_title(contour_title(variable))
    #     ax.set_xlabel("Dry-Bulb Temperature ($^\\circ$ C)")
    #     ax.set_ylabel("Relative Humidity")

    #     cbar = fig.colorbar(cs)
    #     cbar.ax.set_ylabel(contour_cbar_label(variable))

    #     fig.savefig(file, dpi=200, transparent=False)
    #     plt.close(fig)
        

