"""Where the app keeps its files, exposed to the views without importing the data layer."""

from data import paths

__all__ = ["database_path", "log_path", "profile_pictures_dir"]

database_path = paths.database_path
log_path = paths.log_path
profile_pictures_dir = paths.profile_pictures_dir
