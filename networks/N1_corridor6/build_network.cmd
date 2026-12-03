@echo off

echo ========================================
echo Building N1 CORRIDOR-6
echo ========================================

netconvert ^
  --node-files nodes.nod.xml ^
  --edge-files edges.edg.xml ^
  --tllogic-files tls.tll.xml ^
  --no-turnarounds true ^
  --output-file N1.net.xml

if errorlevel 1 (
    echo.
    echo ERROR: Network construction failed.
    exit /b 1
)

echo.
echo N1 CORRIDOR-6 built successfully.