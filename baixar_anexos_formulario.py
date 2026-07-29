"""
Automação para baixar anexos das respostas de um Google Forms.

COMO FUNCIONA
-------------
1. O script ABRE O CHROME SOZINHO com a porta de depuração ativa, usando
   um perfil dedicado (CHROME_USER_DATA_DIR). Não precisa mais abrir o
   Chrome manualmente pelo cmd.
2. Na primeira vez, esse perfil vai estar deslogado — faça login manualmente
   na janela que abrir. Nas próximas execuções o login já fica salvo.
3. O script navega automaticamente para a RESPOSTAS_URL numa aba nova,
   dedicada, para evitar pegar uma aba errada por engano.
4. Localiza os anexos na tela, clica em cada um, espera a nova aba abrir
   (preview do Drive), clica em "Baixar", fecha a aba e volta.

ANTES DE RODAR
---------------
pip install selenium

IMPORTANTE SOBRE OS SELETORES
------------------------------
O HTML do Google Forms usa classes geradas automaticamente que mudam com
frequência (ex: "Wpe2qb", "x1"). Os seletores abaixo são um PONTO DE PARTIDA
com estratégias mais estáveis (aria-label, role, texto), mas é bem provável
que precisem de ajuste fino no seu caso. Veja a seção "COMO AJUSTAR OS
SELETORES" no final deste arquivo.
"""

import os
import time
import glob
import socket
import subprocess
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException


# ========== CONFIGURAÇÕES — AJUSTE AQUI ==========

# Pasta DEDICADA para o perfil do Chrome usado pela automação (não é o seu
# perfil do dia a dia — evite usar a mesma pasta do Chrome que você já usa,
# senão ele "abre e fecha na hora" por já estar em uso por outro processo).
# Sugestão: uma subpasta dentro da pasta do próprio projeto, por exemplo:
# CHROME_USER_DATA_DIR = r"C:\Users\Gestão de Pessoas\Desktop\Bot - Arquivos PDF Forms\ChromeProfile"
CHROME_USER_DATA_DIR = r"C:\Users\Gestão de Pessoas\Desktop\Bot - Arquivos PDF Forms\ChromeProfile"
CHROME_PROFILE_DIRECTORY = "Default"

# Caminho do executável do Chrome. Ajuste se o seu estiver em outro lugar
# (ex.: "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe").
CHROME_EXE_PATH = r"C:\Users\Gestão de Pessoas\AppData\Local\Google\Chrome\Application\chrome.exe"

# Porta de depuração usada para o Selenium se conectar ao Chrome
DEBUG_PORT = 9222

# Pasta onde os arquivos baixados devem cair
PASTA_DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads", "AnexosFormulario")

# URL da resposta específica que você quer processar. Formato real observado:
# https://docs.google.com/forms/d/SEU_ID_DO_FORM/edit#response=ID_DA_RESPOSTA
# Você troca essa URL a cada resposta que for processar.
RESPOSTAS_URL = (
    "https://docs.google.com/forms/d/1HVWnkpNOQPYvr5SXxf94qaYuaujJsBbYN40loTMN7y8"
    "/edit#response=ACYDBNgn_fSgTwucif-ektU8JnRmZyQDZ02X5vzxYSiBSTJjs_96eRVhYIVNp39FC5rYIWs"
)

# Tempo máximo de espera (segundos) por elementos/downloads
TIMEOUT = 20


# ========== SETUP DO NAVEGADOR ==========

def porta_ja_em_uso(porta):
    """Verifica se já existe algo escutando na porta de depuração."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def abrir_chrome_com_depuracao():
    """
    Lança o Chrome automaticamente com a porta de depuração ativa, usando
    o perfil dedicado da automação. Se já existir um Chrome rodando nessa
    porta (por exemplo, você mesmo abriu antes), não abre outro — só
    reaproveita.
    """
    if porta_ja_em_uso(DEBUG_PORT):
        print(f"Chrome já está rodando na porta {DEBUG_PORT}, reaproveitando.")
        return

    os.makedirs(CHROME_USER_DATA_DIR, exist_ok=True)

    comando = [
        CHROME_EXE_PATH,
        f"--remote-debugging-port={DEBUG_PORT}",
        f"--user-data-dir={CHROME_USER_DATA_DIR}",
        f"--profile-directory={CHROME_PROFILE_DIRECTORY}",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    subprocess.Popen(comando)

    # Espera a porta responder antes de deixar o Selenium tentar se conectar
    fim = time.time() + 15
    while time.time() < fim:
        if porta_ja_em_uso(DEBUG_PORT):
            time.sleep(1)  # pequena folga para o Chrome terminar de subir
            return
        time.sleep(0.5)
    raise TimeoutException(
        "O Chrome não respondeu na porta de depuração a tempo. "
        "Confira se CHROME_EXE_PATH está correto."
    )


def montar_driver():
    os.makedirs(PASTA_DOWNLOADS, exist_ok=True)

    # Em vez de abrir um Chrome novo controlado por automação (o que o
    # Google bloqueia com o erro "navegador pode não ser seguro"), abrimos
    # (ou reaproveitamos) um Chrome com porta de depuração ativa e nos
    # conectamos a ele.
    abrir_chrome_com_depuracao()

    options = webdriver.ChromeOptions()
    options.debugger_address = f"127.0.0.1:{DEBUG_PORT}"
    driver = webdriver.Chrome(options=options)
    return driver


def abrir_aba_dedicada(driver, url):
    """
    Abre uma aba NOVA e navega ela para a URL, em vez de reaproveitar
    a aba que já estiver em foco no Chrome. Isso evita o problema de o
    Selenium acabar mexendo numa aba errada (ex.: uma aba de outro site
    que já estava aberta antes do script rodar).
    """
    driver.switch_to.new_window("tab")
    driver.get(url)
    return driver.current_window_handle


# ========== FUNÇÕES DE APOIO ==========

def esperar_novo_arquivo(pasta, arquivos_antes, timeout=60):
    """Espera até aparecer um novo arquivo completo (sem .crdownload) na pasta."""
    fim = time.time() + timeout
    while time.time() < fim:
        atuais = set(glob.glob(os.path.join(pasta, "*")))
        novos = atuais - arquivos_antes
        novos_completos = [f for f in novos if not f.endswith(".crdownload")]
        if novos_completos:
            return novos_completos[0]
        time.sleep(0.5)
    raise TimeoutException("Download não concluiu a tempo.")


def baixar_anexo_atual(driver, wait):
    """
    Assume que o clique no anexo já foi feito e uma nova aba abriu com o
    preview do arquivo (Google Drive). Localiza o botão de download,
    clica, espera o arquivo cair na pasta, e fecha a aba.
    """
    aba_original = driver.current_window_handle
    todas_abas = driver.window_handles

    # Espera a nova aba aparecer
    wait.until(lambda d: len(d.window_handles) > len(todas_abas) - 1)
    nova_aba = [h for h in driver.window_handles if h != aba_original][0]
    driver.switch_to.window(nova_aba)

    # Botão de download no preview do Google Drive.
    # Tenta primeiro por aria-label (mais estável, caso exista em algum
    # elemento pai) e cai para a classe exata observada no HTML como
    # segunda opção.
    try:
        botao_download = wait.until(EC.element_to_be_clickable((
            By.XPATH,
            "//*[@aria-label[contains(., 'Baixar') or contains(., 'Download')]]"
        )))
    except TimeoutException:
        botao_download = wait.until(EC.element_to_be_clickable((
            By.CSS_SELECTOR, "div.pYTkkf-Bz112c-RLmnJb"
        )))

    arquivos_antes = set(glob.glob(os.path.join(PASTA_DOWNLOADS, "*")))
    botao_download.click()

    arquivo_baixado = esperar_novo_arquivo(PASTA_DOWNLOADS, arquivos_antes)
    print(f"Baixado: {arquivo_baixado}")

    driver.close()
    driver.switch_to.window(aba_original)
    return arquivo_baixado


def listar_anexos_na_pagina(driver):
    """
    Retorna a lista de elementos clicáveis que representam anexos na
    página de respostas atual. Filtra para pegar APENAS os que estão
    visíveis na tela do usuário.
    """
    todos_anexos = driver.find_elements(By.XPATH, "//div[@jsname='fmcmS']")
    # Filtra a lista mantendo apenas os anexos que estão visíveis (.is_displayed())
    return [anexo for anexo in todos_anexos if anexo.is_displayed()]


# ========== FLUXO PRINCIPAL ==========

def main():
    driver = montar_driver()
    wait = WebDriverWait(driver, TIMEOUT)

    abrir_aba_dedicada(driver, RESPOSTAS_URL)
    input("Confirme que está logado e na página de respostas correta, depois pressione Enter aqui no terminal...")

    total_baixados = 0

    # Espera explícita pelo(s) anexo(s) aparecer(em) de verdade na página,
    # em vez de contar imediatamente. O Forms é uma SPA — o conteúdo pode
    # levar um instante para renderizar mesmo depois da URL carregar.
    try:
        wait.until(EC.presence_of_element_located((By.XPATH, "//div[@jsname='fmcmS']")))
    except TimeoutException:
        print(
            "Nenhum anexo apareceu a tempo nesta página. Confira se:\n"
            "  - RESPOSTAS_URL é realmente a resposta com anexo (formato #response=...)\n"
            "  - você está logado com a conta certa nessa janela do Chrome\n"
            "  - a página terminou de carregar antes de apertar Enter"
        )

    anexos = listar_anexos_na_pagina(driver)
    quantidade = len(anexos)
    print(f"{quantidade} anexo(s) encontrado(s) nesta página.")

    # Reprocessa por índice (em vez de reusar os elementos da lista original)
    # porque, depois de abrir/fechar abas, os elementos antigos podem ficar
    # "stale" no Selenium mesmo que a página não tenha recarregado.
    for i in range(quantidade):
        anexos_atualizados = listar_anexos_na_pagina(driver)
        if i >= len(anexos_atualizados):
            print(f"Anexo {i + 1} não encontrado mais na página (pulando).")
            continue
        anexo = anexos_atualizados[i]
        nome_anexo = anexo.text.strip() or f"anexo_{i + 1}"
        
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", anexo)
            time.sleep(0.5)  # Pequena pausa para estabilizar
            
            # Força o clique direto na engine do navegador via JavaScript
            driver.execute_script("arguments[0].click();", anexo)
            
            arquivo = baixar_anexo_atual(driver, wait)
            print(f"[{i + 1}/{quantidade}] '{nome_anexo}' -> {arquivo}")
            total_baixados += 1
        except (TimeoutException, NoSuchElementException) as e:
            print(f"[{i + 1}/{quantidade}] Falhou em '{nome_anexo}': {e}")

    print(f"\nConcluído. {total_baixados} de {quantidade} arquivo(s) baixado(s) em: {PASTA_DOWNLOADS}")
    driver.quit()


if __name__ == "__main__":
    main()


# ========== COMO AJUSTAR OS SELETORES ==========
#
# Se o script não encontrar os anexos ou o botão de download, faça:
#
# 1. Abra a página de respostas no Chrome normalmente.
# 2. Clique com o botão direito EM CIMA do anexo (a miniatura/link) →
#    "Inspecionar".
# 3. No painel que abrir, clique com o botão direito na linha destacada
#    (em azul) → Copy → Copy outer HTML.
# 4. Cole esse HTML e me mande — eu ajusto o seletor em
#    `listar_anexos_na_pagina()` exatamente para o seu caso.
# 5. Repita o mesmo processo para o botão "Baixar" dentro do preview do
#    Google Drive (a aba que abre ao clicar no anexo), e me mande também
#    para eu ajustar `baixar_anexo_atual()`.
#
# ========== SE O CHROME NÃO ABRIR SOZINHO ==========
#
# Confira CHROME_EXE_PATH — precisa apontar exatamente para o chrome.exe
# na sua máquina. Para descobrir o caminho certo: clique com o botão
# direito num atalho do Chrome → Propriedades → campo "Local do item"
# (ou "Destino").
#
# Se preferir continuar abrindo o Chrome manualmente (como antes), pode
# rodar o comando abaixo no cmd e simplesmente deixar essa janela aberta
# antes de rodar o script — ele detecta que a porta já está em uso e
# reaproveita:
#
# ""C:\Users\Gestão de Pessoas\AppData\Local\Google\Chrome\Application\chrome.exe"" --remote-debugging-port=9222 --user-data-dir="C:\Users\Gestão de Pessoas\Desktop\Bot - Arquivos PDF Forms\ChromeProfile"
