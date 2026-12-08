# Fuentes (verificadas por el explorer, 2026-12-08)

## Dataset
- Kaggle: https://www.kaggle.com/datasets/fedesoriano/heart-failure-prediction — Soriano, F. (2021). 1.190 registros de 5 fuentes (Cleveland 303, Hungarian 294, Switzerland 123, Long Beach VA 200, Stalog 270), 272 duplicados eliminados → 918. Conteos tomados de un espejo de la ficha (https://huggingface.co/spaces/CardioTrack/CardioTrackTest/blob/main/data/README.md). Licencia (API pública de Kaggle, `licenseName`): «Database: Open Database, Contents: © Original Authors» = ODbL para la base; contenidos © autores originales. Última actualización 2021-09-10.
- Target UCI: https://archive.ics.uci.edu/dataset/45/heart+disease (DOI 10.24432/C52P4X, CC BY 4.0): "num: diagnosis of heart disease (angiographic disease status)", 0 = < 50% estrechamiento de diámetro, 1 = > 50%. → presencia actual, no evento futuro.
- Detrano et al. 1989, Am J Cardiol 64:304–310, doi:10.1016/0002-9149(89)90524-9.
- Códigos ChestPainType/RestingECG/ST_Slope: expansión estándar de UCI (TA angina típica, ATA atípica, NAP dolor no anginoso, ASY asintomático; ST anomalía onda ST-T; LVH hipertrofia ventricular izquierda). No confirmada en fuente primaria de Kaggle.

## Altura (fase 6)
- La Paz, 100 universitarios 20–34 años a 3.700–4.000 m: SpO2 hombres 89,9 % (84–95), mujeres 91,0 % (84–96); FC 77; PAS 114. https://pmc.ncbi.nlm.nih.gov/articles/PMC7542971/ (muestra joven, no normativa).
- SpO2 por altitud y edad: Rojas-Camayo et al., Thorax 2018, https://doi.org/10.1136/thoraxjnl-2017-210598
- Ajuste de Hb por altitud (OMS/CDC legado): +1,9 g/dL a 3.000 m, +3,5 g/dL a 4.000 m. https://cran.r-project.org/web/packages/micronutr/vignettes/haemoglobinaemia.html — la guía OMS 2024 cambia la fórmula (no verificado).
- Perú DHS 2016–2019: menor prevalencia de hipertensión en altura (aPR 0,89). https://pmc.ncbi.nlm.nih.gov/articles/PMC11014732
- No confirmado: FC máxima en andinos, Hb normal de La Paz con cifras.
