#include <boost/json/src.hpp>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
namespace j = boost::json;
using V = j::value;
using Env = std::map<std::string,V>;
using I = int64_t;
[[noreturn]] void fail(const std::string& s) { throw std::runtime_error(s); }
std::string str(const V& v) { auto& s=v.as_string(); return {s.data(),s.size()}; }
bool num(const V& v) { return v.is_int64() || v.is_double(); }
long double number(const V& v) {
    if(v.is_int64()) return v.as_int64();
    if(v.is_double()) return v.as_double();
    fail("numero esperado");
}
V scalar(V v) {
    if(v.is_uint64() || v.is_array() || v.is_object()) fail("escalar fora do subconjunto nativo");
    if(v.is_double() && !std::isfinite(v.as_double())) fail("numero nao finito");
    if(v.is_string() && v.as_string().size()>100000) fail("texto grande demais");
    return v;
}
bool truth(const V& v) {
    if(v.is_null()) return false;
    if(v.is_bool()) return v.as_bool();
    if(num(v)) return number(v)!=0;
    return !v.as_string().empty();
}
V real(long double x) { return scalar(V(static_cast<double>(x))); }
V arithmetic(const std::string& op,const V& a,const V& b) {
    if(op=="+" && a.is_string() && b.is_string()) return scalar(V(str(a)+str(b)));
    if(!num(a)||!num(b)) fail("operacao exige numeros");
    if(a.is_int64() && b.is_int64() && op!="/") {
        I x=a.as_int64(),y=b.as_int64(),z=0;
        if(op=="+") { if(__builtin_add_overflow(x,y,&z)) fail("overflow int64"); }
        else if(op=="-") { if(__builtin_sub_overflow(x,y,&z)) fail("overflow int64"); }
        else if(op=="*") { if(__builtin_mul_overflow(x,y,&z)) fail("overflow int64"); }
        else if(op=="//" || op=="%") {
            if(!y) fail("divisao por zero");
            if(x==std::numeric_limits<I>::min() && y==-1) { if(op=="%") return V(I(0)); fail("overflow int64"); }
            I q=x/y,r=x%y;
            if(r && ((r<0)!=(y<0))) { --q; r+=y; }
            z=op=="//"?q:r;
        } else fail("operador desconhecido");
        return V(z);
    }
    long double x=number(a),y=number(b);
    if(op=="+") return real(x+y);
    if(op=="-") return real(x-y);
    if(op=="*") return real(x*y);
    if(y==0) fail("divisao por zero");
    if(op=="/") return real(x/y);
    if(op=="//") return real(std::floor(x/y));
    if(op=="%") { auto r=std::fmod(x,y); if(r && ((r<0)!=(y<0))) r+=y; return real(r); }
    fail("operador desconhecido");
}
bool compare(const std::string& op,const V& a,const V& b) {
    bool ordered=false; int c=0; bool equal=false;
    if((num(a)||a.is_bool())&&(num(b)||b.is_bool())) {
        auto x=a.is_bool()?static_cast<long double>(a.as_bool()):number(a);
        auto y=b.is_bool()?static_cast<long double>(b.as_bool()):number(b);
        c=(x>y)-(x<y); ordered=true; equal=c==0;
    } else if(a.is_string()&&b.is_string()) { c=str(a).compare(str(b)); ordered=true; equal=c==0; }
    else equal=a.is_null()&&b.is_null();
    if(op=="==") return equal;
    if(op=="!=") return !equal;
    if(!ordered) fail("valores nao comparaveis");
    if(op=="<") return c<0;
    if(op=="<=") return c<=0;
    if(op==">") return c>0;
    if(op==">=") return c>=0;
    fail("comparacao desconhecida");
}
class VM {
    const j::object& funcs;
    size_t steps=0, written=0;
public:
    explicit VM(const j::object& f):funcs(f){}
    V frame(const j::array& code,Env& env,unsigned depth) {
        if(depth>32 || code.size()>100000) fail("limite de codigo/chamadas");
        size_t pc=0; std::vector<V> stack;
        auto pop=[&](){if(stack.empty()) fail("pilha vazia"); V v=std::move(stack.back()); stack.pop_back(); return v;};
        auto jump=[&](const V& v){I n=v.as_int64(); if(n<0||static_cast<uint64_t>(n)>=code.size()) fail("salto invalido"); pc=static_cast<size_t>(n);};
        while(pc<code.size()) {
            if(++steps>300000) fail("limite de instrucoes");
            const auto& in=code[pc++].as_array();
            auto op=str(in.at(0));
            auto arity=[&](size_t n){if(in.size()!=n+1) fail("aridade de opcode invalida");};
            if(op=="CONST") { arity(1); stack.push_back(scalar(in.at(1))); }
            else if(op=="LOAD") { arity(1); stack.push_back(env.at(str(in.at(1)))); }
            else if(op=="LET"||op=="SET") { arity(1); auto k=str(in.at(1)); if((env.count(k)!=0)==(op=="LET")) fail("atribuicao invalida: "+k); env[k]=pop(); }
            else if(op=="UNARY") { arity(1); auto k=str(in.at(1)); auto a=pop(); if(k=="not") stack.emplace_back(!truth(a)); else if(k=="+"&&num(a)) stack.push_back(a); else if(k=="-"&&num(a)) stack.push_back(arithmetic("-",V(I(0)),a)); else fail("unario invalido"); }
            else if(op=="BINARY"||op=="COMPARE"||op=="CHAIN") {
                arity(op=="CHAIN"?2:1); auto b=pop(),a=pop(); auto k=str(in.at(1));
                if(op=="BINARY") stack.push_back(arithmetic(k,a,b));
                else { bool ok=compare(k,a,b); if(op=="COMPARE") stack.emplace_back(ok); else if(ok) stack.push_back(b); else { stack.emplace_back(false); jump(in.at(2)); } }
            }
            else if(op=="BOOL") { arity(0); auto a=pop(); stack.emplace_back(truth(a)); }
            else if(op=="SHORT") { arity(2); auto k=str(in.at(1)); if(stack.empty()||(k!="and"&&k!="or")) fail("short invalido"); if(truth(stack.back())==(k=="or")) jump(in.at(2)); else pop(); }
            else if(op=="JUMP") { arity(1); jump(in.at(1)); }
            else if(op=="JFALSE") { arity(1); if(!truth(pop())) jump(in.at(1)); }
            else if(op=="PRINT") { arity(0); auto a=pop(); auto s=a.is_string()?str(a):a.is_bool()?(a.as_bool()?"True":"False"):a.is_null()?"None":j::serialize(a); written+=s.size()+1; if(written>1000000) fail("limite de saida"); std::cout<<s<<'\n'; }
            else if(op=="CALL") {
                arity(2); auto k=str(in.at(1)); I n=in.at(2).as_int64();
                const auto& f=funcs.at(k).as_object(); const auto& params=f.at("params").as_array();
                if(n<0||static_cast<uint64_t>(n)>stack.size()||static_cast<uint64_t>(n)!=params.size()) fail("argumentos invalidos");
                Env local; for(size_t i=params.size();i>0;--i) { auto p=str(params[i-1]); if(local.count(p)) fail("parametro duplicado"); local[p]=pop(); }
                stack.push_back(frame(f.at("code").as_array(),local,depth+1));
            }
            else if(op=="RETURN"&&depth) { arity(0); return pop(); }
            else if(op=="HALT"&&!depth) { arity(0); return nullptr; }
            else fail("opcode invalido: "+op);
            if(stack.size()>4096||env.size()>4096) fail("limite de pilha/variaveis");
        }
        fail("bytecode sem termino");
    }
};
#include "compiler.hpp"
#include "ai.hpp"
#include <filesystem>
#include <memory>
std::string read_limited(const std::string& path,size_t limit){
    std::ifstream file(path,std::ios::binary);if(!file)fail("arquivo indisponivel: "+path);
    std::string data(limit+1,'\0');
    file.read(data.data(),static_cast<std::streamsize>(data.size()));
    if(file.bad())fail("erro de leitura");
    data.resize(static_cast<size_t>(file.gcount()));
    if(data.size()>limit)fail("arquivo grande demais");
    return data;
}
void execute(const j::object& program){
    if(str(program.at("format"))!="arandu-bytecode"||program.at("version").as_int64()!=1)fail("formato invalido");
    Env env;VM vm(program.at("functions").as_object());vm.frame(program.at("main").as_array(),env,0);
}
#include "package.hpp"
#include "cluster.hpp"
int main(int argc,char** argv) {
    try {
        if(argc==2 && std::string(argv[1])=="--version"){
            std::cout<<"Arandu Native 1.0.0-rc.2\n";
         }else if(argc>=3 && std::string(argv[1])=="pkg"){
            arandu_pkg::command(argc,argv);
        }else if(argc==5 && std::string(argv[1])=="serve-node"){
            arandu_cluster::serve(argv[2],arandu_cluster::port(argv[3]),argv[4]);
        }else if(argc>=5 && argc<=7 && (std::string(argv[1])=="cluster"||std::string(argv[1])=="cluster-retry")){
            std::vector<std::string> nodes;
            for(int i=3;i<argc;++i)nodes.emplace_back(argv[i]);
            std::cout<<j::serialize(arandu_cluster::distributed_matmul(j::parse(read_limited(argv[2],262144)).as_object(),nodes,std::string(argv[1])=="cluster-retry"))<<'\n';
        }else if(argc==2 && std::string(argv[1])=="worker"){
            // One bounded JSON request on stdin; orchestration/transport is external.
            std::string data(2000001,'\0');std::cin.read(data.data(),static_cast<std::streamsize>(data.size()));
            data.resize(static_cast<size_t>(std::cin.gcount()));
            if(data.size()>2000000)fail("requisicao grande demais");
            std::cout<<j::serialize(arandu_ai::execute(j::parse(data).as_object()))<<'\n';
        }else if(argc==3 && std::string(argv[1])=="package"){
            auto manifest=j::parse(read_limited(argv[2],65536)).as_object();
            const auto name=str(manifest.at("name")),version=str(manifest.at("version"));
            static const std::regex n("[A-Za-z][A-Za-z0-9_-]{0,63}"),v("[0-9]+\\.[0-9]+\\.[0-9]+");
            if(!std::regex_match(name,n)||!std::regex_match(version,v))fail("manifesto invalido");
            std::cout<<j::serialize(j::object{{"name",name},{"version",version},{"valid",true}})<<'\n';
        }else if(argc==3 && std::string(argv[1])=="ai"){
            std::cout<<j::serialize(arandu_ai::execute(j::parse(read_limited(argv[2],2000000)).as_object()))<<'\n';
        }else if(argc==3 && std::string(argv[1])=="run"){
            execute(arandu_compiler::compile_source(read_limited(argv[2],100000)));
        }else if(argc==5 && std::string(argv[1])=="compile" && std::string(argv[3])=="-o"){
            namespace fs=std::filesystem;
            if(fs::weakly_canonical(argv[2])==fs::weakly_canonical(argv[4]) ||
               (fs::exists(argv[4])&&fs::equivalent(argv[2],argv[4])))fail("saida deve ser diferente da fonte");
            auto program=arandu_compiler::compile_source(read_limited(argv[2],100000));
            auto data=j::serialize(program);
            if(data.size()>2000000)fail("bytecode grande demais");
            std::ofstream out(argv[4],std::ios::binary);out<<data<<'\n';
            out.close();if(!out)fail("erro ao gravar bytecode");
        }else if(argc==2 || (argc==3&&std::string(argv[1])=="vm")){
            execute(j::parse(read_limited(argv[argc-1],2000000)).as_object());
        }else fail("uso: arandu-native run fonte.aru | compile fonte.aru -o saida.arbc | vm saida.arbc");
        return 0;
    } catch(const std::exception& e) { std::cerr<<"Arandu Native: "<<e.what()<<'\n'; return 1; }
}
