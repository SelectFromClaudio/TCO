{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Ogni scenario caricato finisce nel mart o in quarantena.
with conteggio as (
    select
        (select count(*) from {{ ref('ODS_UTENTE_SCENARIO') }}) as NR_INGRESSO_N,
        (select count(*) from {{ ref('MT_TCO_SCENARIO') }}) as NR_VALIDO_N,
        (select count(*) from {{ ref('SC_ODS_UTENTE_SCENARIO') }}) as NR_SCARTO_N
)

select *
from conteggio
where NR_INGRESSO_N != NR_VALIDO_N + NR_SCARTO_N
