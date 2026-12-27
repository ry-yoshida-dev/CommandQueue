import logging

from ..home import Home
from ..settings import Settings
from . import CommandServer


def main() -> None:
    """Run the server of this machine until it is idle."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    home: Home = Home.locate()
    home.prepare()
    CommandServer(home, Settings.load(home.settings_path)).serve()


if __name__ == "__main__":
    main()
