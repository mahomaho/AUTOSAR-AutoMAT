coverage.exe run %~dp0..\loader.py -s "%~dp0..\artext.py -o artext.arml_ artexttest.swcd_" -a %~dp0\AUTOSAR_MOD_CommonDataTypes.arxml_
coverage.exe html -d %~dp0\html
pause