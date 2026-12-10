// Linux/POSIX cluster: private TCP or mutual TLS 1.3.
#pragma once
#include <arpa/inet.h>
#include <sys/socket.h>
#include <netdb.h>
#include <unistd.h>
#include <poll.h>
#include <fcntl.h>
#include <cerrno>
#include <chrono>
#include <cstdlib>
namespace arandu_cluster {
using Clock=std::chrono::steady_clock;
struct Socket{
    int fd=-1;explicit Socket(int n):fd(n){if(n<0)fail("socket indisponivel");}
    ~Socket(){if(fd>=0)::close(fd);}Socket(const Socket&)=delete;Socket& operator=(const Socket&)=delete;
};
inline void nonblocking(int fd){int f=fcntl(fd,F_GETFL,0);if(f<0||fcntl(fd,F_SETFL,f|O_NONBLOCK)<0)fail("fcntl falhou");}
inline void ready(int fd,short flags,Clock::time_point deadline){
    while(true){
        auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(deadline-Clock::now()).count();
        if(ms<=0)fail("timeout de rede");
        pollfd p{fd,flags,0};int n=poll(&p,1,static_cast<int>(ms));
        if(n>0){if(p.revents&(flags|POLLHUP))return;fail("falha de rede");}
        if(n<0&&errno==EINTR)continue;
        fail("timeout/falha de rede");
    }
}
inline void send_line(int fd,const std::string& body){
    std::string data=body+"\n";auto deadline=Clock::now()+std::chrono::seconds(5);
    size_t pos=0;while(pos<data.size()){
        ready(fd,POLLOUT,deadline);auto n=send(fd,data.data()+pos,data.size()-pos,MSG_NOSIGNAL);
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR))continue;
        if(n<=0)fail("falha ao enviar");
        pos+=static_cast<size_t>(n);
    }
}
inline std::string receive(int fd,size_t limit){
    auto deadline=Clock::now()+std::chrono::seconds(5);std::string out;char buf[4096];
    while(true){
        ready(fd,POLLIN,deadline);auto n=recv(fd,buf,sizeof(buf),0);
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR))continue;
        if(n<=0)fail("requisicao incompleta");
        out.append(buf,static_cast<size_t>(n));
        auto end=out.find('\n');if(end!=std::string::npos){if(end>limit||end+1!=out.size())fail("frame invalido");return out.substr(0,end);}
        if(out.size()>limit)fail("frame grande demais");
    }
}
}
#include "tls.hpp"
namespace arandu_cluster {
inline std::string token(){
    auto p=std::getenv("ARANDU_CLUSTER_TOKEN");
    std::string t=p?p:"";if(t.size()<24||t.size()>256)fail("ARANDU_CLUSTER_TOKEN deve ter 24 a 256 caracteres");return t;
}
inline bool equal(const std::string& a,const std::string& b){
    if(a.size()!=b.size())return false;
    unsigned char diff=0;for(size_t i=0;i<a.size();++i)diff|=static_cast<unsigned char>(a[i]^b[i]);return diff==0;
}
inline unsigned port(const std::string& s){
    if(s.empty()||s.size()>5||s.find_first_not_of("0123456789")!=std::string::npos)fail("porta invalida");
    auto n=std::stoul(s);if(n<1024||n>65535)fail("porta invalida");return static_cast<unsigned>(n);
}
inline void serve(const std::string& host,unsigned p,const std::string& name){
    auto secret=token();
    std::signal(SIGPIPE,SIG_IGN);
    Context ctx(nullptr,SSL_CTX_free);if(tls_enabled())ctx=context(true);
    if(name.empty()||name.size()>64)fail("nome de no invalido");
    Socket listener(socket(AF_INET,SOCK_STREAM,0));int yes=1;
    if(setsockopt(listener.fd,SOL_SOCKET,SO_REUSEADDR,&yes,sizeof(yes))<0)fail("setsockopt falhou");
    sockaddr_in addr{};addr.sin_family=AF_INET;addr.sin_port=htons(static_cast<uint16_t>(p));
    if(inet_pton(AF_INET,host.c_str(),&addr.sin_addr)!=1)fail("bind exige IPv4");
    if(bind(listener.fd,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))<0||listen(listener.fd,16)<0)fail("bind/listen falhou");
    std::cerr<<"Arandu node "<<name<<" listening "<<host<<":"<<p<<'\n';
    while(true){
        int fd=accept(listener.fd,nullptr,nullptr);if(fd<0){if(errno==EINTR)continue;fail("accept falhou");}
        Socket client(fd);
        try{
            nonblocking(fd);Channel channel(fd,ctx.get(),true);
            try{
            auto req=j::parse(channel.recv(262144)).as_object();
            if(!equal(str(req.at("token")),secret))fail("unauthorized");
            auto task=req.at("task").as_object();
            auto op=str(task.at("op"));
            if(op!="mean"&&op!="stats"&&op!="dot"&&op!="matmul"&&op!="linear_regression"&&op!="predict_mlp")fail("operacao remota nao permitida");
            auto output=arandu_ai::execute(task);
            channel.send(j::serialize(j::object{{"ok",true},{"node",name},{"output",std::move(output)}}));
            }catch(const std::exception&){try{channel.send(R"({"ok":false,"error":"request rejected"})");}catch(...){}}
        }catch(const std::exception&){}
    }
}
inline j::object request(const std::string& endpoint,const j::object& task,const std::string& secret){
    auto split=endpoint.rfind(':');if(split==std::string::npos)fail("endpoint exige host:porta");
    auto host=endpoint.substr(0,split),service=std::to_string(port(endpoint.substr(split+1)));
    addrinfo hints{};hints.ai_family=AF_INET;hints.ai_socktype=SOCK_STREAM;addrinfo* raw=nullptr;
    if(getaddrinfo(host.c_str(),service.c_str(),&hints,&raw)!=0||!raw)fail("DNS falhou");
    std::unique_ptr<addrinfo,decltype(&freeaddrinfo)> addrs(raw,freeaddrinfo);
    Socket s(socket(raw->ai_family,raw->ai_socktype,raw->ai_protocol));nonblocking(s.fd);
    if(connect(s.fd,raw->ai_addr,raw->ai_addrlen)<0){
        if(errno!=EINPROGRESS)fail("conexao falhou");
        ready(s.fd,POLLOUT,Clock::now()+std::chrono::seconds(5));int err=0;socklen_t len=sizeof(err);
        if(getsockopt(s.fd,SOL_SOCKET,SO_ERROR,&err,&len)<0||err)fail("conexao falhou");
    }
    Context ctx(nullptr,SSL_CTX_free);if(tls_enabled())ctx=context(false);
    Channel channel(s.fd,ctx.get(),false,host);
    auto payload=j::serialize(j::object{{"token",secret},{"task",task}});
    if(payload.size()>262144)fail("requisicao grande demais");
    channel.send(payload);auto reply=j::parse(channel.recv(2000000)).as_object();
    if(!reply.at("ok").as_bool())fail("worker rejeitou tarefa");
    return reply;
}
inline j::object distributed_matmul(const j::object& task,const std::vector<std::string>& endpoints,bool retry=false){
    if(str(task.at("op"))!="matmul")fail("cluster aceita matmul");
    auto a=arandu_ai::matrix(task.at("a")),b=arandu_ai::matrix(task.at("b"));
    if(a[0].size()!=b.size()||endpoints.size()<2||endpoints.size()>4||a.size()<endpoints.size())fail("dimensoes/nos invalidos");
    if(std::set<std::string>(endpoints.begin(),endpoints.end()).size()!=endpoints.size())fail("endpoints repetidos");
    std::signal(SIGPIPE,SIG_IGN);
    auto secret=token();std::vector<std::future<j::object>> jobs;
    std::vector<size_t> counts;
    for(size_t i=0;i<endpoints.size();++i){
        size_t start=i*a.size()/endpoints.size(),end=(i+1)*a.size()/endpoints.size();counts.push_back(end-start);
        j::array rows;for(size_t r=start;r<end;++r)rows.emplace_back(arandu_ai::json_vec(a[r]));
        j::object part{{"op","matmul"},{"a",std::move(rows)},{"b",task.at("b")},{"workers",1}};
        jobs.push_back(std::async(std::launch::async,[endpoints,i,part,secret,retry]{
            for(size_t n=0;n<(retry?endpoints.size():1);++n){
                try{
                    auto endpoint=endpoints[(i+n)%endpoints.size()];
                    auto reply=request(endpoint,part,secret);
                    if(retry){reply["endpoint"]=endpoint;reply["attempts"]=static_cast<I>(n+1);}
                    return reply;
                }catch(const std::exception&){if(!retry||n+1==endpoints.size())throw;}
            }
            fail("todos os workers falharam");
        }));
    }
    j::array output,nodes;std::set<std::string> seen;
    for(size_t i=0;i<jobs.size();++i){
        auto result=jobs[i].get();auto name=str(result.at("node"));if(!seen.insert(name).second&&!retry)fail("identidade de no repetida");
        auto rows=arandu_ai::matrix(result.at("output"));if(rows.size()!=counts[i]||rows[0].size()!=b[0].size())fail("resposta de worker invalida");
        for(const auto& row:rows)output.emplace_back(arandu_ai::json_vec(row));
        j::object info{{"node",name},{"rows",static_cast<I>(counts[i])}};
        if(retry){info["endpoint"]=result.at("endpoint");info["attempts"]=result.at("attempts");}
        nodes.emplace_back(std::move(info));
    }
    return {{"output",std::move(output)},{"nodes",std::move(nodes)}};
}
}
