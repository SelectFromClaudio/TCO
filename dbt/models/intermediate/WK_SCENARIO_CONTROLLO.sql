{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Tutti gli scenari, con il motivo di scarto se l'input non è utilizzabile.
-- Costo ACI: vale quello scritto dall'utente; se manca, quello del codice per l'anno d'imposta.
{% set obbligatori = [
    'CD_SCENARIO', 'NR_ANNO_IMPOSTA', 'CD_REGIONE', 'CD_ALIMENTAZIONE', 'NR_EMISSIONE_CO2_GKM',
    'DT_ORDINE', 'DT_CONCESSIONE', 'DT_PRIMA_IMMATRICOLAZIONE', 'FL_ACCESSORIO', 'IM_CANONE_EUR',
    'NR_PERCORRENZA_KM', 'NR_PERCORRENZA_PRIVATA_KM',
    'FL_CARBURANTE_PRIVATO_AZIENDA', 'IM_RAL_EUR', 'PC_CONTRIBUTO_DIPENDENTE', 'FL_MASSIMALE',
    'FL_FIGLIO_CARICO', 'PC_CONTRIBUTO_DATORE_MASSIMALE', 'PC_CONTRIBUTO_DATORE_ALTRO'
] %}
{% set importi = [
    'NR_EMISSIONE_CO2_GKM', 'NR_CONSUMO_L100KM', 'NR_CONSUMO_KG100KM', 'NR_CONSUMO_KWH100KM',
    'IM_CANONE_EUR', 'IM_ALTRO_COSTO_IMPONIBILE_EUR', 'IM_ALTRO_COSTO_ESENTE_EUR',
    'IM_COSTO_ACI_EUR_KM', 'IM_PREZZO_CARBURANTE_EUR', 'IM_PREZZO_ENERGIA_EUR_KWH',
    'NR_PERCORRENZA_KM', 'NR_PERCORRENZA_PRIVATA_KM', 'IM_RAL_EUR', 'PC_CONTRIBUTO_DIPENDENTE',
    'IM_ALTRO_FRINGE_BENEFIT_EUR', 'IM_TRATTENUTA_EUR', 'PC_CONTRIBUTO_DATORE_MASSIMALE',
    'PC_CONTRIBUTO_DATORE_ALTRO'
] %}
with carburante as (
    select distinct
        CD_CARBURANTE,
        CD_UNITA_MISURA
    from {{ ref('RF_CARBURANTE') }}
    where CD_CARBURANTE != 'NON_CLASSIFICATO'
),

regione as (
    select distinct CD_REGIONE
    from {{ ref('RF_PROVINCIA') }}
),

modello_aci as (
    select
        EK_ACI_MODELLO,
        year(DT_VALIDITA_DA) as NR_ANNO_IMPOSTA,
        concat_ws(' ', DE_MARCA, DE_MODELLO) as DE_MODELLO_ACI,
        CD_ALIMENTAZIONE,
        IM_COSTO_ACI_EUR_KM
    from {{ ref('RF_COSTO_ACI') }}
)

select
    o.* replace (
        coalesce(o.IM_COSTO_ACI_EUR_KM, m.IM_COSTO_ACI_EUR_KM) as IM_COSTO_ACI_EUR_KM
    ),
    m.DE_MODELLO_ACI,
    case
        when o.IM_COSTO_ACI_EUR_KM is not null then 'UTENTE'
        when m.IM_COSTO_ACI_EUR_KM is not null then 'TABELLA'
    end as CD_ORIGINE_COSTO_ACI,
    c.CD_UNITA_MISURA,
    case
        when o.FL_VALORE_ILLEGGIBILE then 'VALORE_NON_LEGGIBILE'
        when (
            false
            {% for c in obbligatori %}
                or o.{{ c }} is null
            {% endfor %}
            or coalesce(o.IM_COSTO_ACI_EUR_KM::text, o.EK_ACI_MODELLO) is null
        )
            then 'CAMPO_OBBLIGATORIO_MANCANTE'
        when count(*) over (partition by o.CD_SCENARIO) > 1 then 'SCENARIO_DUPLICATO'
        when (
            false
            {% for c in importi %}
                or coalesce(o.{{ c }}, 0) < 0
            {% endfor %}
        )
            then 'VALORE_NEGATIVO'
        when
            greatest(
                o.PC_CONTRIBUTO_DIPENDENTE,
                o.PC_CONTRIBUTO_DATORE_MASSIMALE + o.PC_CONTRIBUTO_DATORE_ALTRO
            ) > 100
            then 'PERCENTUALE_FUORI_INTERVALLO'
        when r.CD_REGIONE is null then 'REGIONE_SCONOSCIUTA'
        when o.CD_ALIMENTAZIONE not in ('ELETTRICA', 'PLUGIN', 'ALTRA') then 'ALIMENTAZIONE_SCONOSCIUTA'
        when o.EK_ACI_MODELLO is not null and m.EK_ACI_MODELLO is null
            then 'MODELLO_ACI_SCONOSCIUTO'
        when o.CD_ALIMENTAZIONE != m.CD_ALIMENTAZIONE then 'ALIMENTAZIONE_INCOERENTE'
        when o.CD_CARBURANTE is not null and c.CD_CARBURANTE is null then 'CARBURANTE_SCONOSCIUTO'
        when o.NR_PERCORRENZA_KM = 0 or o.NR_PERCORRENZA_PRIVATA_KM > o.NR_PERCORRENZA_KM
            then 'PERCORRENZA_INCOERENTE'
        when
            o.DT_ORDINE > o.DT_CONCESSIONE or year(o.DT_CONCESSIONE) > o.NR_ANNO_IMPOSTA
            then 'DATE_INCOERENTI'
        when
            o.CD_ALIMENTAZIONE in ('ELETTRICA', 'PLUGIN')
            and (o.NR_CONSUMO_KWH100KM is null or o.IM_PREZZO_ENERGIA_EUR_KWH is null)
            then 'ENERGIA_ELETTRICA_MANCANTE'
        when
            o.CD_ALIMENTAZIONE = 'ALTRA' and o.NR_CONSUMO_KWH100KM is not null
            then 'CONSUMO_INCOERENTE'
        when
            o.CD_ALIMENTAZIONE = 'ELETTRICA'
            and coalesce(o.CD_CARBURANTE, o.NR_CONSUMO_L100KM::text, o.NR_CONSUMO_KG100KM::text) is not null
            then 'CONSUMO_INCOERENTE'
        when
            o.CD_ALIMENTAZIONE in ('PLUGIN', 'ALTRA')
            and (
                c.CD_CARBURANTE is null
                or (o.NR_CONSUMO_L100KM is not null) != (c.CD_UNITA_MISURA = 'EUR_L')
                or (o.NR_CONSUMO_KG100KM is not null) != (c.CD_UNITA_MISURA = 'EUR_KG')
            )
            then 'CONSUMO_INCOERENTE'
    end as DE_MOTIVO_SCARTO
from {{ ref('ODS_UTENTE_SCENARIO') }} as o
left join carburante as c on o.CD_CARBURANTE = c.CD_CARBURANTE
left join regione as r on o.CD_REGIONE = r.CD_REGIONE
left join modello_aci as m
    on o.EK_ACI_MODELLO = m.EK_ACI_MODELLO and o.NR_ANNO_IMPOSTA = m.NR_ANNO_IMPOSTA
