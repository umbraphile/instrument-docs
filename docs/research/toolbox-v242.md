# Toolbox Workbench: официальный состав

Источник: Ansys Help, Workbench User's Guide (v242, 2024 R2; для установленной 2024 R1 = v241 состав сверить с локальным манифестом). Дата: 06.12.2026. Exa.

- Toolbox Pane: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2h_toolbox.html
- Analysis Systems: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2h_standanal.html
- Component Systems: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2h_utilsys.html
- Custom Systems: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2h_customsys.html
- Design Exploration: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2_help.html (раздел Design Exploration)
- Имена компонент систем (таблицы): https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/act_cust_wb/act_dev_appendix_wbsyscomp.html

Категории Toolbox ровно четыре: Analysis Systems, Component Systems, Custom Systems, Design Exploration. Показ зависит от установленных продуктов и лицензий.

## Analysis Systems (39)

Ansys Electronics Systems · Ansys Motion · Coupled Field Harmonic · Coupled Field Modal · Coupled Field Static · Coupled Field Transient · Eigenvalue Buckling · Electric · Explicit Dynamics · Fluid Flow - Icing (CFX) · Fluid Flow - Icing (FENSAP) · Fluid Flow - Icing (Fluent) · Fluid Flow (CFX) · Fluid Flow (Fluent) · Fluid Flow (Fluent with Fluent Meshing) · Fluid Flow (Polyflow) · Harmonic Acoustics · Harmonic Response · Hydrodynamic Diffraction · Hydrodynamic Response · LS-DYNA · LS-DYNA Acoustics · LS-DYNA Restart · Magnetostatic · Modal Acoustics · Modal · Random Vibration · Response Spectrum · Rigid Dynamics · Speos · Static Acoustics · Static Structural · Steady-State Thermal · Structural Optimization · Substructure Generation · Thermal-Electric · Throughflow and Throughflow (BladeGen) · Transient Structural · Transient Thermal · Turbomachinery Fluid Flow

## Component Systems (37)

ACP-Pre и ACP-Post · Autodyn · BladeGen · CFX · Chemkin · Discovery · Engineering Data · EnSight (Forte) · External Data · External Model · Fluent · Fluent (with Fluent Meshing) · Forte · Geometry · Granta MI · Granta Selector · ICEM CFD · Icepak · Injection Molding Data · Material Designer · Mechanical APDL · Mechanical Model · Mesh · Microsoft Office Excel · Performance Map · Polyflow · Results · Sherlock Pre and Post · System Coupling · Turbo Setup · TurboGrid · Vista AFD · Vista CCD и Vista CCD with CCM · Vista CPD · Vista RTD · Vista TF

## Custom Systems (9)

AM DED Process · AM LPBF Inherent Strain · AM LPBF Thermal-Structural · FSI: Fluid Flow (Ansys CFX) > Static Structural · FSI: Fluid Flow (Fluent) > Static Structural · Pre-Stress Modal · Random Vibration · Response Spectrum · Thermal-Stress

## Design Exploration (5)

3D ROM · Direct Optimization · Parameters Correlation · Response Surface · Response Surface Optimization

## Что это значит для атласа

- В текущем атласе нет: Coupled Field Harmonic/Modal/Static/Transient, Fluid Flow - Icing (три), Harmonic Acoustics, Static Acoustics, Modal Acoustics, LS-DYNA Acoustics, LS-DYNA Restart, Substructure Generation (есть как модуль, но не как система), Throughflow, Turbomachinery Fluid Flow, Structural Optimization (есть отдельные страницы оптимизации), Electric как система, Ansys Electronics Systems, Ansys Motion (есть Motion), Hydrodynamic Diffraction/Response (есть Aqwa одной страницей).
- Из компонентных нет: ACP-Pre/Post как систем, BladeGen, Discovery как система (есть страница), EnSight (Forte), External Model, Granta MI/Selector, Injection Molding Data, Mechanical Model, Microsoft Office Excel, Performance Map, Results, Sherlock Pre/Post, System Coupling (есть в платформе), Turbo Setup, Vista AFD/CCD/CPD/RTD/TF, Chemkin (есть модуль), Forte (есть модуль), Fluent (есть модуль).
- Custom Systems отсутствуют полностью.
- Design Exploration: нет 3D ROM, Direct Optimization, Parameters Correlation, Response Surface, Response Surface Optimization.
- Страницы модулей и страницы систем — разные сущности: у системы свой состав ячеек (Appendix B), у модуля своя функция. В атласе нужны обе: Toolbox-каталог (системы) и модули (что внутри).

## Состав ячеек (примеры из Appendix B)

- Coupled Field Static: Engineering Data, Geometry, Model, Setup, Solution, Results.
- Fluid Flow (Fluent): Geometry, Mesh, Setup, Solution, Results.
- Fluid Flow (Fluent with Fluent Meshing): Geometry, Mesh, Setup, Solution, Results.
- Fluid (component): Setup, Solution.
- Material Designer: Engineering Data, Material Designer.
- Turbo Setup: Turbo Setup.
- TurboGrid: Turbo Mesh.
- Turbomachinery Fluid Flow: Turbo Mesh, Setup, Solution, Results.
