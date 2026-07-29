# Google Forms Attachment Downloader

Automação que baixa todos os anexos de uma resposta específica de um
Google Forms, um a um, sem intervenção manual repetida.

## Tecnologias utilizadas

- Python 3
- Selenium (conexão via porta de depuração remota do Chrome)

## Como instalar/configurar

```bash
pip install selenium
```

Ajuste no início do script:
- `CHROME_USER_DATA_DIR` — pasta dedicada para o perfil do Chrome usado
  pela automação (recomenda-se não usar o perfil do dia a dia)
- `CHROME_EXE_PATH` — caminho do executável do Chrome
- `RESPOSTAS_URL` — URL da resposta do formulário a processar
  (formato `.../edit#response=ID_DA_RESPOSTA`)

## Exemplo de uso

1. Rode o script:

```bash
   python baixar_anexos_formulario.py
```

2. Na primeira execução, faça login manualmente na janela do Chrome que
   abrir (login fica salvo para as próximas vezes)
3. Confirme no terminal que está na página de respostas correta
4. O script localiza todos os anexos visíveis e baixa um por um,
   informando o progresso no terminal

> Os seletores usados (classes do Google Forms) podem mudar com o tempo.
> O próprio script traz, ao final do arquivo, o passo a passo de como
> capturar o HTML certo para ajustar os seletores quando necessário.

## Estrutura do repositório

```
google-forms-attachment-downloader/
├── baixar_anexos_formulario.py
├── requirements.txt
└── README.md
```
