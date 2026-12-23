{% snapshot ODS_MIMIT_IMPIANTO_STORICO %}
{{ config(
    unique_key='EK_MIMIT_IMPIANTO',
    strategy='check',
    check_cols=['CD_HASH_RECORD'],
    updated_at='TS_ESTRAZIONE',
    snapshot_meta_column_names={
        'dbt_valid_from': 'TS_VALIDITA_DA',
        'dbt_valid_to': 'TS_VALIDITA_A',
        'dbt_scd_id': 'ID_IMPIANTO',
        'dbt_updated_at': 'TS_AGGIORNAMENTO'
    }
) }}

-- I nomi di gestore e impianto possono contenere il separatore. L'àncora è il campo
-- "Tipo Impianto": la bandiera lo precede, gli ultimi cinque campi si leggono da destra
-- e ciò che resta in mezzo è il nome dell'impianto.
-- Il gestore, che può essere una persona fisica, non viene portato oltre L0.
    with estrazione as (
        select
            DT_ESTRAZIONE,
            max(CD_RUN) as CD_RUN
        from {{ source('l0', 'T_MIMIT_IMPIANTO') }}
        {% if var('data_estrazione_impianto') %}
    where DT_ESTRAZIONE = date '{{ var("data_estrazione_impianto") }}'
    {% endif %}
        group by DT_ESTRAZIONE
        order by DT_ESTRAZIONE desc
        limit 1
    ),

    campi as (
        select
            r.*,
            string_split(r.DE_RIGA, r.CD_SEPARATORE) as CAMPI,
            len(string_split(r.DE_RIGA, r.CD_SEPARATORE)) as N,
            list_position(
                list_transform(
                    string_split(r.DE_RIGA, r.CD_SEPARATORE),
                    lambda x: upper(trim(x)) in ('STRADALE', 'AUTOSTRADALE')
                ), true
            ) as P
        from {{ source('l0', 'T_MIMIT_IMPIANTO') }} as r
        inner join estrazione as e
            on r.DT_ESTRAZIONE = e.DT_ESTRAZIONE and r.CD_RUN = e.CD_RUN
    ),

    impianto as (
        select
            trim(CAMPI[1]) as EK_MIMIT_IMPIANTO,
            trim(CAMPI[P - 1]) as DE_BANDIERA,
            upper(trim(CAMPI[P])) as CD_TIPO_IMPIANTO,
            trim(array_to_string(CAMPI[P + 1:N - 5], ' ')) as DE_IMPIANTO,
            trim(CAMPI[N - 3]) as DE_COMUNE,
            trim(CAMPI[N - 2]) as CD_PROVINCIA,
            try_cast(CAMPI[N - 1] as double) as NR_LATITUDINE,
            try_cast(CAMPI[N] as double) as NR_LONGITUDINE,
            CD_SORGENTE,
            CD_RUN,
            TS_CARICAMENTO,
            DT_ESTRAZIONE::timestamp as TS_ESTRAZIONE
        from campi
        where N >= 10 and P >= 4
    )

    select
        *,
        md5(concat_ws(
            '|', DE_BANDIERA, CD_TIPO_IMPIANTO, DE_IMPIANTO, DE_COMUNE, CD_PROVINCIA,
            NR_LATITUDINE, NR_LONGITUDINE
        )) as CD_HASH_RECORD
    from impianto
{% endsnapshot %}
