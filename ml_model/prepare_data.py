"""Compatibility entry point for the data preparation pipeline."""

if __package__:
    from .src import prepare_data as pipeline
else:
    from src import prepare_data as pipeline

MONTHLY_KEYS = pipeline.MONTHLY_KEYS
aggregate_transactions = pipeline.aggregate_transactions
build_cells = pipeline.build_cells
build_features = pipeline.build_features
checker_base = pipeline.checker_base
clean_transactions = pipeline.clean_transactions
load_segments = pipeline.load_segments
prepare_data = pipeline.prepare_data
main = pipeline.main


if __name__ == "__main__":
    main()
