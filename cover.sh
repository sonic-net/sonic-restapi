set -e

export GOROOT=/usr/local/go
export GOPATH=$HOME/go

mkdir -p               $GOPATH/src
cp -r go-server-server "$GOPATH/src"

coverage_dir=$PWD
cd "$GOPATH/src/go-server-server"

go tool cover -html="$coverage_dir/coverage.cov" -o="$coverage_dir/htmlcov/coverage.html"

go install github.com/t-yuki/gocover-cobertura@latest
"$GOPATH/bin/gocover-cobertura" < "$coverage_dir/coverage.cov" > "$coverage_dir/coverage.xml"
