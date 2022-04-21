import setuptools

with open("README.md", "r") as fh:
    long_description = fh.read()

setuptools.setup(
    name="AutoMAT",                         # This is the name of the package
    version="2.0.0",                        # The initial release version
    author="Mattias Holmqvist",             # Full name of the author
    description="AutoMAT AUTOSAR product suite",
    long_description=long_description,      # Long description read from the the readme file
    long_description_content_type="text/markdown",
    packages=["AutoMAT"],#setuptools.find_packages(),    # List of all python modules to be installed
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: gpl",
        "Operating System :: OS Independent",
    ],                                      # Information to filter the project on PyPi website
    python_requires='>=3.9',                # Minimum version requirement of the package
    #py_modules=["AutoMAT"],                 # Name of the python package
    package_dir={'AutoMAT':'AutoMAT'},             # Directory of the source code of the package
    install_requires=['lxml','pyside6']     # Install other dependencies if any
)