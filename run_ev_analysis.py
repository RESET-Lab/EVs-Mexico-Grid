import os, sys
import argparse
import ev_load_profile_analysis as ev_analysis
import utils as u
import logging_config
import logging
from datetime import datetime


def run():
    parser = argparse.ArgumentParser(description='EV Load Profile')

    parser.add_argument('--verbosity', '-v',
                        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
                        default='INFO',
                        help='Set logging verbosity level (default: INFO)')
    parser.add_argument('--log-file', '-l',
                        type=str,
                        default=None,
                        help='Path to log file (optional). If not specified, logs only to console.')
    parser.add_argument('--workers', '-w',
                        type=int,
                        default=None,
                        help='Number of parallel workers (default: CPU count - 1). Set to 1 to disable parallel processing.')
    parser.add_argument('--dry-run', '-n',
                        action='store_true',
                        default=False,
                        help='Validate config and input files without running the pipeline. Exits 0 if valid, 1 if errors found.')

    args = parser.parse_args()

    logging_config.setup_logging(verbosity=args.verbosity, log_file=args.log_file)
    logger = logging.getLogger("run_ev_analysis")

    dt_start = datetime.now()
    dt_start_str = dt_start.strftime("%Y-%m-%d %H:%M:%S")

    logger.info("=" * 60)
    logger.info(f"Starting EV Load Profile Analysis: {dt_start_str}")
    logger.info("=" * 60)

    logger.info(f"Logging level: {args.verbosity}")
    if args.log_file:
        logger.info(f"Log file: {args.log_file}")

    if args.dry_run:
        logger.info("Dry-run mode: validating config and input files...")
        errors = []
        try:
            evlpa = ev_analysis.EVLPA(n_workers=1)
            input_dir = evlpa.input_directory
            required_files = [
                evlpa.ev_csv_path,
                evlpa.chr_pdf_path,
                evlpa.chr_pdf_hr_offset_path,
                evlpa.chr_class_path,
                evlpa.ev_habits_path,
            ]
            for proj, path in evlpa.ev_projections_paths.items():
                required_files.append(path)
            for f in required_files:
                if not os.path.isfile(f):
                    errors.append(f"Missing input file: {f}")
            if not os.path.isdir(input_dir):
                errors.append(f"Input directory not found: {input_dir}")
            if errors:
                for e in errors:
                    logger.error(e)
                logger.error(f"Dry-run FAILED: {len(errors)} issue(s) found.")
                sys.exit(1)
            else:
                logger.info(f"Dry-run OK: config valid, {len(required_files)} input files found, "
                            f"{len(evlpa.city_list)} cities, {len(evlpa.projections)} projections, "
                            f"{len(evlpa.scenario_dict)} scenarios.")
                sys.exit(0)
        except Exception as e:
            logger.exception(f"Dry-run FAILED: config could not be loaded: {e}")
            sys.exit(1)

    try:
        evlpa = ev_analysis.EVLPA(n_workers=args.workers)
        logger.debug(f"Available projections: {evlpa.projections}")
        logger.debug(f"Available cities: {', '.join(evlpa.city_list)}")

        evlpa.run()
        dt_end = datetime.now()
        dt_end_str = dt_end.strftime("%Y-%m-%d %H:%M:%S")
        
        # Calculate total process time
        total_time = dt_end - dt_start
        total_seconds = total_time.total_seconds()
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = int(total_seconds % 60)
        
        logger.info("=" * 60)
        logger.info(f"EV Load Profile Analysis completed successfully: {dt_end_str}")
        logger.info("=" * 60)
        logger.info(f"Total process time: {hours:02d}:{minutes:02d}:{seconds:02d} ({total_seconds:.2f} seconds)")
        logger.info("=" * 60)

    except Exception as e:
        logger.exception(f"Error during EV Load Profile Analysis: {e}")
        sys.exit(1)


if __name__ == '__main__':
    run()

