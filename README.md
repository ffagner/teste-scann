# OMR Scanner — Leitor de Cartão-Resposta

Sistema completo para escanear cartões-resposta via foto de celular usando Python + OpenCV.

## Estrutura do Projeto

```
omr-scanner/
├── backend/
│   ├── app.py              # Servidor Flask (API REST)
│   └── omr_processor.py   # Engine de visão computacional (OpenCV)
├── frontend/
│   └── public/
│       └── index.html      # Interface web
└── requirements.txt
```

## Instalação

### 1. Crie um ambiente virtual

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate     # Windows
```

### 2. Instale as dependências

```bash
pip install -r requirements.txt
```

## Rodando o projeto

### Backend (API Flask)

```bash
cd backend
python app.py
```

O servidor inicia em: `http://localhost:5000`

### Frontend

Abra `frontend/public/index.html` diretamente no navegador,  
**ou** sirva com qualquer servidor estático:

```bash
# Python
cd frontend/public
python3 -m http.server 8080
# Acesse: http://localhost:8080
```

## Como usar

1. Abra o frontend no navegador
2. Confirme que a URL do servidor aponta para `http://localhost:5000/api/scan`
3. Envie uma foto do cartão-resposta (câmera do celular ou arquivo)
4. Configure o número de questões
5. Opcionalmente, insira o gabarito em JSON: `{"1":"A","2":"C","3":"B"}`
6. Clique em **Escanear Cartão**

## API

### POST /api/scan

**Form data:**

| Campo          | Tipo   | Descrição                              |
|----------------|--------|----------------------------------------|
| `image`        | File   | Foto do cartão (JPG/PNG)               |
| `num_questions`| int    | Número de questões esperadas (padrão: 26) |
| `answer_key`   | string | JSON com gabarito (opcional)           |

**Resposta:**

```json
{
  "success": true,
  "answers": {"1": "A", "2": "C", "3": "B", ...},
  "total_questions": 26,
  "score": 18,
  "score_total": 26,
  "debug_image_b64": "<base64 da imagem anotada>",
  "warnings": []
}
```

## Pipeline de Processamento (OpenCV)

```
Foto → Redimensionar → Cinza + Blur + Threshold
     → Detectar contorno do cartão (4 cantos)
     → Corrigir perspectiva (warpPerspective)
     → Detectar bolhas (contornos circulares)
     → Agrupar em grid (linhas × colunas)
     → Medir preenchimento de cada bolha
     → Determinar resposta por questão
     → Retornar JSON + imagem anotada
```

## Dicas para melhores resultados

- **Iluminação**: boa luz, sem sombras sobre o cartão
- **Enquadramento**: cartão deve ocupar >60% da imagem
- **Ângulo**: foto o mais frontal possível
- **Foco**: imagem nítida, sem desfoque
- **Caneta preta**: bolhas bem preenchidas
