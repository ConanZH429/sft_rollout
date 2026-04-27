import pathlib
from argparse import ArgumentParser



def parse_args():
    parser = ArgumentParser()
    parser.add_argument("--repo_path", type=str, required=True, help="The path to the repository")
    parser.add_argument("--language", type=str, required=True, help="The language of the repository")
    return parser.parse_args()

def main():
    args = parse_args()
    repo_path = args.repo_path
    language = args.language
    
    ast


if __name__ == "__main__":
    main()