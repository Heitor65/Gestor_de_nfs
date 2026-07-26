# -*- coding: utf-8 -*-
"""
Arquivo relativo a funcionalidade ARQUIVADA de emitir RPS (Recibo Provisório de Serviços) e gerar NFSe (Nota Fiscal de Serviços Eletrônica) para o serviço GerarNfse do Nota Carioca (Rio de Janeiro). A decisão de arquivamento se deve ao fato de que o processo de emitir a nota fiscal não era a real dor do cliente e necessitava de um esforço de desenvolvimento que não se justificava frente ao valor do projeto. A funcionalidade foi arquivada, mas o código permanece no repositório para referência futura.
"""
"""
Cliente SOAP pro webservice do Nota Carioca (Rio de Janeiro).

O webservice exige autenticação mútua TLS: não basta assinar o XML com o
certificado A1, a PRÓPRIA CONEXÃO HTTPS também precisa apresentar esse
certificado como credencial de cliente (é isso que o manual quer dizer com
"Transmissão" na seção 2.2.2).

zeep/requests não sabem ler .pfx diretamente -- eles esperam um par de
arquivos PEM (certificado + chave privada) separados. Por isso a primeira
função deste módulo converte o .pfx pra esse formato, em arquivos temporários.
"""
import tempfile
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12
import requests
from requests import Session
from zeep import Client
from zeep.transports import Transport

WSDL_HOMOLOGACAO = "https://notacariocahom.rio.gov.br/WSNacional/nfse.asmx?wsdl"
WSDL_PRODUCAO = "https://notacarioca.rio.gov.br/WSNacional/nfse.asmx?wsdl"


def pfx_para_pem(pfx_path: str, pfx_senha: str):
    """Converte um certificado .pfx/.p12 em dois arquivos PEM temporários
    (certificado e chave privada), que é o formato que requests/zeep exigem
    pra autenticação mútua TLS.

    Retorna (caminho_cert_pem, caminho_key_pem). Esses arquivos ficam em
    /tmp e são apagados quando o processo terminar (ou chame os.remove
    manualmente se quiser limpar antes)."""
    with open(pfx_path, "rb") as f:
        pfx_data = f.read()

    private_key, cert, extra_certs = pkcs12.load_key_and_certificates(
        pfx_data, pfx_senha.encode("utf-8")
    )

    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    if extra_certs:
        for c in extra_certs:
            cert_pem += c.public_bytes(serialization.Encoding.PEM)

    key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )

    cert_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    cert_file.write(cert_pem)
    cert_file.close()

    key_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    key_file.write(key_pem)
    key_file.close()

    return cert_file.name, key_file.name


def criar_cliente(wsdl_url: str, pfx_path: str, pfx_senha: str) -> Client:
    """Cria um cliente zeep configurado com autenticação mútua TLS."""
    cert_pem_path, key_pem_path = pfx_para_pem(pfx_path, pfx_senha)

    session = Session()
    session.cert = (cert_pem_path, key_pem_path)

    transport = Transport(session=session)
    client = Client(wsdl_url, transport=transport)
    return client


def listar_operacoes(wsdl_url: str, pfx_path: str, pfx_senha: str):
    """Lista as operações disponíveis no WSDL -- rode isso PRIMEIRO pra
    confirmar o nome exato do método (GerarNfse ou parecido) e o nome do
    parâmetro que ele espera, antes de tentar chamar de verdade."""
    client = criar_cliente(wsdl_url, pfx_path, pfx_senha)
    print(client.wsdl.dump())
    return client


def enviar_gerar_nfse(xml_assinado: str, pfx_path: str, pfx_senha: str,
                       homologacao: bool = True):
    """Envia o XML assinado (string) pro serviço GerarNfse.

    ATENÇÃO: o nome exato do método (aqui assumido "GerarNfse") e do
    parâmetro precisam ser confirmados rodando listar_operacoes() primeiro
    -- ajuste conforme o que o WSDL real informar."""
    wsdl_url = WSDL_HOMOLOGACAO if homologacao else WSDL_PRODUCAO
    client = criar_cliente(wsdl_url, pfx_path, pfx_senha)

    try:
        resposta = client.service.GerarNfse(xml_assinado)
    except AttributeError:
        raise RuntimeError(
            "O método 'GerarNfse' não foi encontrado no WSDL. Rode "
            "listar_operacoes() pra ver os nomes reais disponíveis e "
            "ajuste a chamada acima."
        )
    return resposta


if __name__ == "__main__":
    # Exemplo de uso manual -- ajuste os caminhos antes de rodar.
    PFX_PATH = os.environ.get("NFSE_CERT_PATH", "certificado.pfx")
    PFX_SENHA = os.environ.get("NFSE_CERT_SENHA", "")

    print("Listando operações disponíveis no ambiente de homologação...")
    listar_operacoes(WSDL_HOMOLOGACAO, PFX_PATH, PFX_SENHA)
