#!/bin/bash

echo "--------------START BUILD-----------"

# Check if pip3 is available
if command -v pip3 &> /dev/null; then
    echo "pip3 is installed. Version:"
    pip3 --version
else
    echo "pip3 is not installed"
fi

python3 -m venv .venv
source .venv/bin/activate

echo "Building Project Packages........"
pip install -r requirements.txt

# echo "Set Django settings module"


echo "Migrating the Databases........."
# python3 manage.py makemigrations --noinput
# python3 manage.py migrate --noinput

echo "Collect static files"
python3 manage.py collectstatic --noinput --clear

echo "--------------END OF BUILD-----------"
