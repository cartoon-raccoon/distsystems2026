# ThirstyDC

A postprocessing water model for datacenter water usage

ThirstyDC is a water model that calculates datacenter water usage based on energy draw, dry-bulb temperature, relative humidity, and dry heat fraction. It wraps the OpenDC project, by calling it and running the model on its output.

ThirstyDC builds on the work done by the [OpenDC-STEAM](https://arxiv.org/pdf/2603.12381) project. It uses the workloads defined by that project (Surf, Marconi, and Google Borg) as its source material, and uses the traces outputted by OpenDC as its input.

## Usage

Run `python main.py --help` to see example usage and CLI arguments.

## Operation

ThirstyDC creates an `input` directory into which it generates the experiment and topology files expected by OpenDC. It then calls OpenDC on the requested workloads, which then generates the `output` directory containing the `.parquet` traces. ThirstyDC reuses this directory as its own output directory as well.

### Output

ThirstyDC has two operating modes: sweep and run, which affect its output.

In sweep mode, ThirstyDC sweeps the model over a prespecified range of temperatures and humidities along a constant energy draw and dry heat fraction, and outputs it as a `.parquet` file directly in `output`, so as to not clash with any OpenDC-generated files. The filename will start with `sweep`.

In run mode, ThirstyDC runs OpenDC on the specified workloads, and then runs the model on its output, specifically the `host.parquet` file, which contains the energy draw per timestep. It then outputs a `waterUsage.parquet` file directly alongside all other OpenDC-generated Parquet files.

## Report

As part of this project, a report was also written. It is available on [Overleaf](https://www.overleaf.com/project/6af1b6917e01ce4208aa00a7/share#266bb2957c2d01f3aeaabd0bb666b10d4422bbee85985bd2).

## AI Disclosure

AI was used to adapt the topology and input generation code from OpenDC-STEAM, as well as to implement command-line argument parsing. The core model (`model.py`) was hand-written, as was any code that reads Parquet files, and model sensitivity sweep code.
