coverage.exe run %~dp0..\loader.py -nv -j 1 -s %~dp0\automattest.py -a %~dp0\AUTOSAR_MOD_ECUConfigurationParameters.arxml_ %~dp0\AUTOSAR_MOD_ECUConfigurationParameters2.arxml_
coverage.exe html -d %~dp0\html
pause