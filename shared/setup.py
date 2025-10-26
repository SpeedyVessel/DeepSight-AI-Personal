from setuptools import setup, find_packages

setup(
    name="rmq_client",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        "pika>=1.3.0"
    ]
)
