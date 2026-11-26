"""
Módulo de parsing e normalização de entradas de números de RPs (Patrimônios).
Suporta formatos individuais, sequências 'inicio:fim', listas separadas por vírgula
ou quebras de linha, além de combinação mista e deduplicação mantendo a ordem.
"""

from typing import List


def parse_rp_input(input_text: str) -> List[str]:
    """
    Realiza o parse de uma string de entrada contendo RPs e retorna uma lista
    normalizada de strings, sem duplicatas e preservando a ordem original.

    Formatos suportados:
    - Intervalo: '100:105' -> ['100', '101', '102', '103', '104', '105']
    - Vírgula: '101, 102, 103'
    - Quebras de linha: '101\\n102\\n103'
    - Espaços e múltiplos delimitadores: '101, 102\\n103:105 106'
    """
    if not input_text or not input_text.strip():
        return []

    # Primeiro, normaliza quebras de linha e vírgulas dividindo em tokens
    raw_tokens = []
    # Divide por quebra de linha
    for line in input_text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Divide por vírgula
        for comma_part in line.split(','):
            comma_part = comma_part.strip()
            if not comma_part:
                continue
            # Divide por espaços extras se existirem (preservando intervalos compostos como 1:5)
            for token in comma_part.split():
                token = token.strip()
                if token:
                    raw_tokens.append(token)

    result_list: List[str] = []
    seen = set()

    for token in raw_tokens:
        if ':' in token:
            parts = token.split(':')
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                start = int(parts[0])
                end = int(parts[1])
                step = 1 if start <= end else -1
                for num in range(start, end + step, step):
                    val = str(num)
                    if val not in seen:
                        seen.add(val)
                        result_list.append(val)
            else:
                # Se não for numérico válido, trata o token literal
                cleaned = token.strip()
                if cleaned and cleaned not in seen:
                    seen.add(cleaned)
                    result_list.append(cleaned)
        else:
            cleaned = token.strip()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                result_list.append(cleaned)

    return result_list
