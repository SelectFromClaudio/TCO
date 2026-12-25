{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Di ogni scenario vale l'ultima run che lo contiene. I duplicati nella stessa run restano
-- entrambi e finiscono in quarantena. La virgola decimale è accettata, il separatore delle
-- migliaia no.
{% set testi = ['CD_VEICOLO', 'EK_ACI_MODELLO', 'CD_REGIONE', 'CD_ALIMENTAZIONE', 'CD_CARBURANTE'] %}
{% set date = ['DT_ORDINE', 'DT_CONCESSIONE', 'DT_PRIMA_IMMATRICOLAZIONE'] %}
{% set flag = ['FL_ACCESSORIO', 'FL_CARBURANTE_PRIVATO_AZIENDA', 'FL_MASSIMALE', 'FL_FIGLIO_CARICO'] %}
{% set numeri = [
    'NR_EMISSIONE_CO2_GKM', 'NR_CONSUMO_L100KM', 'NR_CONSUMO_KG100KM', 'NR_CONSUMO_KWH100KM',
    'IM_CANONE_EUR', 'IM_ALTRO_COSTO_IMPONIBILE_EUR', 'IM_ALTRO_COSTO_ESENTE_EUR',
    'IM_COSTO_ACI_EUR_KM', 'IM_PREZZO_CARBURANTE_EUR', 'IM_PREZZO_ENERGIA_EUR_KWH',
    'NR_PERCORRENZA_KM', 'NR_PERCORRENZA_PRIVATA_KM', 'IM_RAL_EUR', 'PC_CONTRIBUTO_DIPENDENTE',
    'IM_ALTRO_FRINGE_BENEFIT_EUR', 'IM_TRATTENUTA_EUR', 'PC_CONTRIBUTO_DATORE_MASSIMALE',
    'PC_CONTRIBUTO_DATORE_ALTRO'
] %}
with sorgente as (
    -- la prima select garantisce le colonne anche se nessun file caricato le contiene
    select
        null::varchar as CD_VEICOLO,
        null::varchar as EK_ACI_MODELLO
    where false
    union all by name
    select *
    from {{ source('l0', 'T_UTENTE_SCENARIO') }}
),

ultima_run as (
    select
        *,
        upper(trim(CD_SCENARIO)) as CD_SCENARIO_PULITO
    from sorgente
    qualify rank() over (partition by CD_SCENARIO_PULITO order by DT_ESTRAZIONE desc, CD_RUN desc) = 1
),

tipizzato as (
    select
        nullif(CD_SCENARIO_PULITO, '') as CD_SCENARIO,
        try_cast(NR_ANNO_IMPOSTA as integer) as NR_ANNO_IMPOSTA,
        {% for c in testi %}
            nullif(upper(trim({{ c }})), '') as {{ c }},
        {% endfor %}
        {% for c in date %}
            try_cast({{ c }} as date) as {{ c }},
        {% endfor %}
        {% for c in flag %}
            case lower(trim({{ c }})) when 'true' then true when 'false' then false end as {{ c }},
        {% endfor %}
        {% for c in numeri %}
            case
                when isfinite(try_cast(replace({{ c }}, ',', '.') as double))
                    then try_cast(replace({{ c }}, ',', '.') as double)
            end as {{ c }},
        {% endfor %}
        -- un valore scritto ma non interpretabile non va confuso con un campo vuoto
        (
            (trim(NR_ANNO_IMPOSTA) != '' and try_cast(NR_ANNO_IMPOSTA as integer) is null)
            {% for c in date %}
                or (trim({{ c }}) != '' and try_cast({{ c }} as date) is null)
            {% endfor %}
            {% for c in flag %}
                or lower(trim({{ c }})) not in ('', 'true', 'false')
            {% endfor %}
            {% for c in numeri %}
                or (
                    trim({{ c }}) != ''
                    and not coalesce(isfinite(try_cast(replace({{ c }}, ',', '.') as double)), false)
                )
            {% endfor %}
        ) as FL_VALORE_ILLEGGIBILE,
        DT_ESTRAZIONE::date as DT_ESTRAZIONE,
        CD_SORGENTE,
        CD_RUN,
        TS_CARICAMENTO
    from ultima_run
)

select
    *,
    row_number() over (order by CD_SCENARIO, CD_RUN) as NR_RIGA
from tipizzato
