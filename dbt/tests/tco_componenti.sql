{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Le componenti danno il totale, i null hanno sempre un motivo e il vantaggio per il dipendente
-- non supera quello possibile al cambio di soglia (40 euro a 20.000 + 65 a 25.000).
select CD_SCENARIO
from {{ ref('MT_TCO_SCENARIO') }}
where
    abs(
        IM_CANONE_EUR + IM_ALTRO_COSTO_EUR + IM_ENERGIA_AZIENDA_EUR + IM_IVA_INDETRAIBILE_EUR
        + IM_CONTRIBUTO_DATORE_EUR - IM_TRATTENUTA_EUR - IM_COSTO_AZIENDA_EUR
    ) > 0.03
    or abs(IM_NETTO_SENZA_AUTO_EUR - IM_NETTO_CON_AUTO_EUR - IM_COSTO_DIPENDENTE_EUR) > 0.02
    or IM_COSTO_DIPENDENTE_EUR < -105
    or (IM_COSTO_AZIENDA_NETTO_EUR is null or IM_COSTO_DIPENDENTE_EUR is null)
    != (DE_MOTIVO_ESCLUSIONE is not null)
