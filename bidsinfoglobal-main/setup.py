from setuptools import setup, find_packages

setup(
    name='bidsinfoglobal',
    version='1.2.5',
    author='Priyanshu Maity | Abhineet Bhattacharjee',
    author_email='priyanshu.maity2006@gmail.com | abhineetbhattacharjee@gmail.com',
    description='A package to optimize tender-related website data scraping using several functions, classes and configurations.',
    url='https://github.com/kp848309/bidsinfoglobal',
    packages=find_packages(),
    entry_points={
        'console_scripts': [
            'bidsinfoglobal = bidsinfoglobal.cli:main',
        ],
    },
    classifiers=[
        'Programming Language :: Python :: 3',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.10',
    install_requires=['pandas', 'selenium', 'colorama', 'deep-translator', 'python-dateutil'],
    include_package_data=True,
    license='MIT'
)
